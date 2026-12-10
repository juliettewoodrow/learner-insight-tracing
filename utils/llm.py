"""
llm.py -- Unified LLM provider dispatch + caching + token tracking.

Two public functions:

  call(prompt, model, force_refresh=False)
      One-shot call with a single string prompt. Used by summary generators.

  call_with_prefix(prefix_text, suffix_text, model, force_refresh=False)
      Two-part call. The prefix can be large and shared across calls --
      Anthropic prompt caching applies cache_control to it, so repeated
      calls are cheap within a single run. Other providers just see the
      concatenation prefix + "\\n\\n" + suffix.

Both go through utils/llm_cache.py (sha256 over model+full_prompt) so
cross-run hits are free. token_tracker is updated on every real API call.

Why both shapes: historical. Summary generation uses single-prompt calls;
scorers use the two-part shape so the ~long CONDITIONAL_PREFIX or
MARGINAL_PREFIX can sit in Anthropic's ephemeral cache for the duration
of a run.

model slug helper:
    slug(model)  -> short filesystem-safe tag used in output dir names.
"""

import os
import random
import time

from utils import llm_cache
from utils.token_tracker import tracker


# Cap generous enough that thinking models (Gemini 3.1 Pro, OpenAI o-class)
# have room for reasoning tokens before emitting JSON. Only what's actually
# produced gets billed.
MAX_OUTPUT_TOKENS = 8192


# Per-provider singleton clients. Constructing a fresh client per call
# spins up a new httpx connection pool (default ~100 sockets) each time,
# which under parallel workers leaks file descriptors fast enough to trip
# macOS's per-process EMFILE ceiling even with ulimit -n at 1M. All three
# SDK clients are thread-safe and meant to be reused across calls.
_GEMINI_CLIENT = None
_ANTHROPIC_CLIENT = None
_OPENAI_CLIENT = None


def _gemini_client():
    global _GEMINI_CLIENT
    if _GEMINI_CLIENT is None:
        from google import genai
        from google.genai import types
        # 900_000 ms = 15 min. Flex tier can sit in queue longer than 5 min;
        # _with_retry treats timeouts as retryable so callers see slower-but-
        # reliable completion rather than hard failures.
        http_options = types.HttpOptions(timeout=900_000)
        _GEMINI_CLIENT = genai.Client(
            api_key=os.environ["GEMINI_API_KEY"],
            http_options=http_options,
        )
    return _GEMINI_CLIENT


def _anthropic_client():
    global _ANTHROPIC_CLIENT
    if _ANTHROPIC_CLIENT is None:
        import anthropic
        _ANTHROPIC_CLIENT = anthropic.Anthropic()
    return _ANTHROPIC_CLIENT


def _openai_client():
    global _OPENAI_CLIENT
    if _OPENAI_CLIENT is None:
        import openai
        _OPENAI_CLIENT = openai.OpenAI()
    return _OPENAI_CLIENT


# ---- Rate-limit retry --------------------------------------------------------
# All three providers throw rate-limit / transient-server errors with different
# exception types and messages. Match by string since SDK class hierarchies vary
# across versions. Backoff: 1s, 2s, 4s, 8s, 16s + jitter -> ~31s max wait
# before final failure.
#
# Includes 503 / "service unavailable" / "internal server error" because
# Gemini Flash backend periodically returns these under load (especially on
# thinking calls). They are transient and worth retrying with the same backoff
# as rate-limit errors -- semantically "server is overloaded right now."

_RATE_LIMIT_MARKERS = ("429", "rate limit", "rate_limit", "resource_exhausted",
                       "too many requests", "quota",
                       # transient server-side overload, also worth retrying
                       "503", "service unavailable", "service_unavailable",
                       "internal server error", "internal_server_error",
                       "unavailable", "overloaded",
                       # timeouts (we set a 15-min HTTP timeout per Gemini
                       # call; hung connections raise these and are retryable)
                       "timeout", "timed out",
                       "deadline exceeded", "deadlineexceeded", "deadline_exceeded",
                       # 504 = Gateway Timeout (server-side queue exceeded)
                       "504",
                       # 499 = client cancelled (often a transport hiccup mid-stream).
                       # Retrying is safe; the prior request was abandoned, not committed.
                       "499", "cancelled")


def _is_rate_limit_error(e):
    msg = str(e).lower()
    return any(m in msg for m in _RATE_LIMIT_MARKERS)


def _with_retry(fn, max_attempts=8, base_delay=1.0, max_delay=60.0):
    """Retry fn() on rate-limit errors with exponential backoff + jitter.
    Re-raises non-rate-limit errors immediately so real bugs aren't masked."""
    last_exc = None
    for attempt in range(max_attempts):
        try:
            return fn()
        except Exception as e:
            if not _is_rate_limit_error(e):
                raise
            last_exc = e
            if attempt == max_attempts - 1:
                break
            delay = min(max_delay, base_delay * (2 ** attempt))
            delay += random.uniform(0, delay * 0.25)
            print(f"  [rate-limit retry {attempt + 1}/{max_attempts - 1}] "
                  f"sleeping {delay:.1f}s: {e}")
            time.sleep(delay)
    raise last_exc


def detect_api(model):
    """Return 'anthropic' | 'gemini' | 'openai' for a model name."""
    if "claude" in model:
        return "anthropic"
    if "gemini" in model:
        return "gemini"
    return "openai"


def slug(model):
    """
    Short filesystem-safe tag for a model name. Used in output paths so
    runs with different models land in different dirs automatically.
    Add entries here when you try a new model.
    """
    return {
        "claude-opus-4-6":         "opus",
        "claude-opus-4-7":         "opus47",
        "claude-sonnet-4-5":       "sonnet",
        "claude-sonnet-4-6":       "sonnet46",
        "claude-haiku-4-5-20251001": "haiku",
        "gemini-2.5-pro":          "gemini25pro",
        "gemini-3.1-pro-preview":  "gemini31pro",
        "gemini-3-flash-preview":  "gemini3flash",
        "gpt-5":                   "gpt5",
        "gpt-5.4":                 "gpt54",
        "gpt-5.4-mini":            "gpt54mini",
    }.get(model, model.replace("-", "").replace(".", ""))


# ---- Single-prompt call ------------------------------------------------------

def call(prompt, model, force_refresh=False, temperature=None,
         cache_nonce=None, max_output_tokens=None):
    """
    One-shot call -- send `prompt` to `model`, return response text.

    temperature: optional sampling temperature (float). Currently honored
        on Gemini only; other providers ignore it (use their defaults).
    cache_nonce: optional int that participates in the cache key but not
        the API call. Use to keep N independent stochastic samples of the
        same prompt cached separately (cache_nonce=0..N-1).
    max_output_tokens: override MAX_OUTPUT_TOKENS for this call. On Gemini,
        thinking + output share this budget, so callers that produce long
        structured outputs (e.g. ranking K=11 candidates) need a higher
        cap to avoid mid-JSON truncation.
    """
    if force_refresh:
        llm_cache.delete(model, prompt, nonce=cache_nonce)

    cached = llm_cache.get(model, prompt, nonce=cache_nonce)
    if cached is not None:
        tracker.add_cache_hit()
        return cached

    cap = max_output_tokens if max_output_tokens is not None else MAX_OUTPUT_TOKENS

    api = detect_api(model)
    if api == "anthropic":
        text = _anthropic_single(prompt, model, max_tokens=cap)
    elif api == "gemini":
        text = _gemini(prompt, model, temperature=temperature, max_tokens=cap)
    else:
        text = _openai(prompt, model, max_tokens=cap)

    llm_cache.put(model, prompt, text, nonce=cache_nonce)
    return text


# ---- Two-part (prefix + suffix) call -----------------------------------------

def call_with_prefix(prefix_text, suffix_text, model, force_refresh=False,
                     max_output_tokens=None):
    """
    Two-part call. The model sees prefix + "\\n\\n" + suffix. Anthropic gets
    them as two content blocks so cache_control applies to the prefix;
    other providers get the concatenation.

    max_output_tokens: override MAX_OUTPUT_TOKENS for this call. Same
        semantics as call() -- on Gemini, thinking + output share the cap,
        so a long structured output (e.g. K+1 PMF over many candidates)
        may need a higher cap to avoid mid-JSON truncation.
    """
    full_prompt = prefix_text + "\n\n" + suffix_text

    if force_refresh:
        llm_cache.delete(model, full_prompt)

    cached = llm_cache.get(model, full_prompt)
    if cached is not None:
        tracker.add_cache_hit()
        return cached

    cap = max_output_tokens if max_output_tokens is not None else MAX_OUTPUT_TOKENS

    api = detect_api(model)
    if api == "anthropic":
        text = _anthropic_two_part(prefix_text, suffix_text, model, max_tokens=cap)
    elif api == "gemini":
        text = _gemini(full_prompt, model, max_tokens=cap)
    else:
        text = _openai(full_prompt, model, max_tokens=cap)

    llm_cache.put(model, full_prompt, text)
    return text


# ---- Gemini context-cached prefix --------------------------------------------

# Gemini Pro requires a minimum cached-content size. Empirically ~4096 tokens
# (~16k chars) for 2.5/3.1 Pro. We refuse to cache prefixes shorter than this
# threshold; the API would reject the create() and fall back is messy.
_GEMINI_CACHE_MIN_CHARS = 18_000

# Cached input is billed at ~25% of the normal input rate on Gemini Pro.
# Used by the smoke test + the cost-aware tracker if/when wired in.
GEMINI_CACHED_INPUT_DISCOUNT = 0.25


class GeminiCachedPrefix:
    """
    Context manager: upload a long prefix once as a Gemini context cache,
    then issue cheap suffix-only calls against it.

    Usage:
        with GeminiCachedPrefix(prefix_text, model="gemini-3.1-pro-preview") as c:
            r1 = c.call(suffix_a, temperature=1.3, cache_nonce=("monkey", 0))
            r2 = c.call(suffix_b, temperature=1.3, cache_nonce=("monkey", 1))

    The local LLM cache (utils/llm_cache.py) keys on
    `sha256(model + (prefix + "\\n\\n" + suffix))` so that callers can switch
    between cached and non-cached code paths without invalidating prior runs.

    Falls back to inlined `_gemini(prefix + suffix)` calls when:
      - the model is not a Gemini model
      - the prefix is below the minimum cacheable size

    On __exit__ the Gemini-side cache object is best-effort deleted so we
    don't accumulate them. Failures are swallowed; the cache will TTL out
    on its own.

    Thread-safe across worker threads only because each `GeminiCachedPrefix`
    instance owns its own cache. Do not share an instance across threads.
    """

    def __init__(self, prefix_text, model, ttl_seconds=120):
        self.prefix_text = prefix_text
        self.model = model
        self.ttl_seconds = ttl_seconds
        self._cache_obj = None     # google.genai cached content object
        self._fallback = False     # True -> emulate via plain _gemini calls

    def __enter__(self):
        if detect_api(self.model) != "gemini":
            self._fallback = True
            return self
        if len(self.prefix_text) < _GEMINI_CACHE_MIN_CHARS:
            self._fallback = True
            return self
        try:
            from google.genai import types
            client = _gemini_client()
            self._cache_obj = client.caches.create(
                model=self.model,
                config=types.CreateCachedContentConfig(
                    contents=[
                        types.Content(
                            role="user",
                            parts=[types.Part(text=self.prefix_text)],
                        )
                    ],
                    ttl=f"{self.ttl_seconds}s",
                ),
            )
        except Exception as e:
            # If anything fails (size, quota, transient), fall back to inline.
            tqdm_print = lambda *a, **k: None
            try:
                from tqdm import tqdm
                tqdm_print = tqdm.write
            except Exception:
                pass
            tqdm_print(f"  [cache] gemini cache create failed ({type(e).__name__}: {e}); falling back to inline")
            self._fallback = True
        return self

    def __exit__(self, exc_type, exc, tb):
        if self._cache_obj is not None:
            try:
                _gemini_client().caches.delete(name=self._cache_obj.name)
            except Exception:
                pass
        self._cache_obj = None

    # last-call usage stats, populated each call() so smoke tests can read them
    last_usage = None

    def call(self, suffix_text, temperature=None, cache_nonce=None,
             force_refresh=False, max_output_tokens=None):
        full_prompt = self.prefix_text + "\n\n" + suffix_text

        if force_refresh:
            llm_cache.delete(self.model, full_prompt, nonce=cache_nonce)

        hit = llm_cache.get(self.model, full_prompt, nonce=cache_nonce)
        if hit is not None:
            tracker.add_cache_hit()
            self.last_usage = None
            return hit

        cap = max_output_tokens if max_output_tokens is not None else MAX_OUTPUT_TOKENS

        if self._fallback or self._cache_obj is None:
            text = _gemini(full_prompt, self.model, temperature=temperature, max_tokens=cap)
            llm_cache.put(self.model, full_prompt, text, nonce=cache_nonce)
            return text

        # Cached path: only send the suffix as new content; the prefix lives
        # in the cache.
        from google.genai import types
        cfg_kwargs = {
            "max_output_tokens": cap,
            "cached_content": self._cache_obj.name,
        }
        if temperature is not None:
            cfg_kwargs["temperature"] = temperature
        tier = _gemini_service_tier()
        if tier:
            cfg_kwargs["service_tier"] = tier
        client = _gemini_client()
        response = _with_retry(lambda: client.models.generate_content(
            model=self.model,
            contents=suffix_text,
            config=types.GenerateContentConfig(**cfg_kwargs),
        ))
        usage = response.usage_metadata
        cached_tok = getattr(usage, "cached_content_token_count", 0) or 0
        # Total prompt_token_count includes the cached portion. Bill the
        # cached portion at the discounted rate by routing it through a
        # "thinking" bucket isn't quite right; for now we just record
        # them as input tokens (slight overcount of cost in tracker).
        tracker.add(
            input_tokens=usage.prompt_token_count or 0,
            output_tokens=usage.candidates_token_count or 0,
            thinking_tokens=getattr(usage, "thoughts_token_count", 0) or 0,
        )
        self.last_usage = {
            "prompt_token_count": usage.prompt_token_count or 0,
            "cached_content_token_count": cached_tok,
            "candidates_token_count": usage.candidates_token_count or 0,
            "thoughts_token_count": getattr(usage, "thoughts_token_count", 0) or 0,
        }
        if not response.candidates:
            feedback = getattr(response, "prompt_feedback", None)
            reason = getattr(feedback, "block_reason", "unknown") if feedback else "no candidates"
            raise RuntimeError(f"Gemini returned no candidates (block_reason={reason})")
        text_parts = [
            p.text for p in response.candidates[0].content.parts
            if hasattr(p, "text") and p.text
        ]
        text = "".join(text_parts).strip()
        llm_cache.put(self.model, full_prompt, text, nonce=cache_nonce)
        return text


# ---- Provider-specific helpers -----------------------------------------------

def _anthropic_single(prompt, model, max_tokens=MAX_OUTPUT_TOKENS):
    client = _anthropic_client()
    response = _with_retry(lambda: client.messages.create(
        model=model,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    ))
    tracker.add(
        input_tokens=response.usage.input_tokens or 0,
        output_tokens=response.usage.output_tokens or 0,
    )
    return response.content[0].text.strip()


def _anthropic_two_part(prefix_text, suffix_text, model, max_tokens=MAX_OUTPUT_TOKENS):
    """
    Cache control on the shared prefix. cache_read + cache_creation tokens
    are counted in the input bucket; slightly over-counts cost for cache
    reads (billed at ~10% of normal) but keeps the tracker simple.
    """
    client = _anthropic_client()
    response = _with_retry(lambda: client.messages.create(
        model=model,
        max_tokens=max_tokens,
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": prefix_text, "cache_control": {"type": "ephemeral"}},
                {"type": "text", "text": suffix_text},
            ],
        }],
    ))
    usage = response.usage
    input_tokens = (
        (usage.input_tokens or 0)
        + (getattr(usage, "cache_creation_input_tokens", 0) or 0)
        + (getattr(usage, "cache_read_input_tokens", 0) or 0)
    )
    tracker.add(input_tokens=input_tokens, output_tokens=usage.output_tokens or 0)
    return response.content[0].text.strip()


# Gemini service tier. We default to "flex" everywhere -- 50% cheaper than
# Standard on 3.1 Pro for the same model. Override at the shell level only
# when needed: `GEMINI_SERVICE_TIER=standard python score.py ...`.
#
# Valid SDK values (from google.genai.types.ServiceTier):
#   "flex"      -- lower-priority queue, ~50% off (default here)
#   "standard"  -- normal queue, full price
#   "priority"  -- higher-priority queue, premium
#   "unspecified" -- API picks
#
# Set to empty / unset to also skip the kwarg entirely (Standard implicit).
GEMINI_DEFAULT_TIER = "flex"


def _gemini_service_tier():
    import os
    val = os.environ.get("GEMINI_SERVICE_TIER", GEMINI_DEFAULT_TIER)
    if not val or not val.strip():
        return None
    return val.strip().lower()


def _gemini(full_prompt, model, temperature=None, max_tokens=MAX_OUTPUT_TOKENS):
    from google.genai import types
    client = _gemini_client()
    cfg_kwargs = {"max_output_tokens": max_tokens}
    if temperature is not None:
        cfg_kwargs["temperature"] = temperature
    tier = _gemini_service_tier()
    if tier:
        cfg_kwargs["service_tier"] = tier
    response = _with_retry(lambda: client.models.generate_content(
        model=model,
        contents=full_prompt,
        config=types.GenerateContentConfig(**cfg_kwargs),
    ))
    usage = response.usage_metadata
    tracker.add(
        input_tokens=usage.prompt_token_count or 0,
        output_tokens=usage.candidates_token_count or 0,
        thinking_tokens=getattr(usage, "thoughts_token_count", 0) or 0,
    )

    # PROHIBITED_CONTENT is Gemini's unblockable safety bucket -- no setting
    # disables it, so retrying is futile for those prompts.
    if not response.candidates:
        feedback = getattr(response, "prompt_feedback", None)
        reason = getattr(feedback, "block_reason", "unknown") if feedback else "no candidates"
        raise RuntimeError(f"Gemini returned no candidates (block_reason={reason})")

    text_parts = [
        p.text for p in response.candidates[0].content.parts
        if hasattr(p, "text") and p.text
    ]
    return "".join(text_parts).strip()


def _openai(full_prompt, model, max_tokens=MAX_OUTPUT_TOKENS):
    client = _openai_client()
    response = _with_retry(lambda: client.chat.completions.create(
        model=model,
        max_completion_tokens=max_tokens,
        messages=[{"role": "user", "content": full_prompt}],
    ))
    usage = response.usage
    reasoning = getattr(getattr(usage, "completion_tokens_details", None), "reasoning_tokens", 0) or 0
    tracker.add(
        input_tokens=usage.prompt_tokens or 0,
        output_tokens=(usage.completion_tokens or 0) - reasoning,
        thinking_tokens=reasoning,
    )
    return response.choices[0].message.content.strip()
