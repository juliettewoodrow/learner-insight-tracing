"""
token_tracker.py — Thread-safe token usage tracker for LLM calls.

Accumulates input, output, and thinking tokens across parallel calls,
then prints a cost summary.

Usage:
    from utils.token_tracker import tracker
    tracker.add(input_tokens=100, output_tokens=50, thinking_tokens=200)
    tracker.print_summary("gemini-3.1-pro-preview")
"""

import os
import threading

# Pricing per million tokens: (input, output, thinking)
# Gemini thinking tokens are billed at the output rate
MODEL_PRICING = {
    "gemini-3.1-pro-preview":  (2.00, 12.00, 12.00),
    "gemini-3-flash-preview":  (0.30,  2.50,  2.50),    # verify current rates before trusting
    "gemini-2.5-pro":          (1.25, 10.00, 10.00),
    "gemini-embedding-2":      (0.20,  0.00,  0.00),    # embeddings: input only, no output
    "claude-opus-4-6":        (15.00, 75.00, 75.00),
    "claude-sonnet-4-5":      (3.00, 15.00, 15.00),
    "gpt-5.4":                (2.50, 15.00, 15.00),
    "gpt-5.4-mini":           (0.75, 4.50, 4.50),
    "gpt-5":                  (2.00, 8.00, 8.00),
}


# Gemini service-tier multipliers. Flex is 50% off Standard for both input
# and output (incl thinking) on 3.1 Pro and Flash. Only applies to the
# generation models -- embedding pricing is unaffected.
_FLEX_DISCOUNT = 0.5
_FLEX_ELIGIBLE = {"gemini-3.1-pro-preview", "gemini-3-flash-preview", "gemini-2.5-pro"}

# Mirror of utils.llm.GEMINI_DEFAULT_TIER. Kept duplicated to avoid importing
# llm.py here (llm.py imports this module, so a top-level import would cycle).
_GEMINI_DEFAULT_TIER = "flex"


def _gemini_tier():
    val = os.environ.get("GEMINI_SERVICE_TIER", _GEMINI_DEFAULT_TIER)
    return val.strip().lower() if val else None


class TokenTracker:
    def __init__(self):
        self._lock = threading.Lock()
        self.input_tokens = 0
        self.output_tokens = 0
        self.thinking_tokens = 0
        self.calls = 0
        self.cache_hits = 0

    def add(self, input_tokens=0, output_tokens=0, thinking_tokens=0):
        with self._lock:
            self.input_tokens += input_tokens
            self.output_tokens += output_tokens
            self.thinking_tokens += thinking_tokens
            self.calls += 1

    def add_cache_hit(self):
        with self._lock:
            self.cache_hits += 1

    def reset(self):
        with self._lock:
            self.input_tokens = 0
            self.output_tokens = 0
            self.thinking_tokens = 0
            self.calls = 0
            self.cache_hits = 0

    def print_summary(self, model=None):
        """
        Print token usage. If `model` is given and known, also estimates cost
        using MODEL_PRICING. Pass model=None when totals span multiple models
        (e.g. multi-method generate runs) -- cost line is omitted.
        """
        with self._lock:
            total = self.input_tokens + self.output_tokens + self.thinking_tokens
            print()
            print(f"Token usage ({model or 'mixed / unknown'}):")
            print(f"  API calls:       {self.calls}")
            print(f"  Cache hits:      {self.cache_hits}")
            print(f"  Input tokens:    {self.input_tokens:,}")
            print(f"  Output tokens:   {self.output_tokens:,}")
            print(f"  Thinking tokens: {self.thinking_tokens:,}")
            print(f"  Total tokens:    {total:,}")

            pricing = MODEL_PRICING.get(model) if model else None
            if pricing:
                in_price, out_price, think_price = pricing
                # Halve Gemini pricing when the run is on the Flex tier.
                tier = _gemini_tier()
                if tier == "flex" and model in _FLEX_ELIGIBLE:
                    in_price    *= _FLEX_DISCOUNT
                    out_price   *= _FLEX_DISCOUNT
                    think_price *= _FLEX_DISCOUNT
                    tier_note = "  (flex tier, -50%)"
                else:
                    tier_note = ""
                cost = (
                    self.input_tokens / 1e6 * in_price
                    + self.output_tokens / 1e6 * out_price
                    + self.thinking_tokens / 1e6 * think_price
                )
                print(f"  Est. cost:       ${cost:.4f}{tier_note}")
            elif model is None:
                print(f"  Est. cost:       (mixed models -- omitted)")
            else:
                print(f"  Est. cost:       (no pricing for {model})")


# Global instance — import and use from anywhere
tracker = TokenTracker()
