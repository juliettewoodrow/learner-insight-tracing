"""
utils/course_context.py - per-course "what this class is" prose blocks.

Method prompts that want shared course-level grounding (general_v2, etc.) inject
one of these via the dataset config rather than hardcoding a single course's
context. dataset.json points at a constant here via course_context_ref:
    "course_context_ref": "utils.course_context:CIP_CONTEXT"

When you add a new course (CS109, future quarter, etc.), add a new constant
here and reference it in that bucket's dataset.json.
"""


CIP_CONTEXT = """About Code in Place (CIP): CIP is a free online 6-week introduction to Python computer science course offered by Stanford each spring. It's modeled on Stanford's CS106A. Students work through Python assignments and meet weekly on zoom in small sections led by volunteer Section Leaders (SLs). Each year there are around 10,000 students and 1,000 volunteer SLs from all around the globe. Most students are adult beginners with no prior programming experience; English is often a second language.

The first two weeks of the course are Karel the robot where students learn and practice control flow (if statements, for loops, while loops) and some function decomposition. The assignments for these two weeks are: warmup, housekarel, jigsaw, 2023, piles, stonemason, fill karel. The optional challenge assignments are: midpoint, checkerboard. In section the first week, students work together with their SL to solve hosptialkarel and in the second week spreadbeepers.

The next two weeks (3 and 4) are console programming where students practice control flow in python outside of Karel and learn and use variables, input, print, typecasting. The assignments are: madlibs, helloname, multiply2nums, dogyears, nsideddice, jokebot, 10random, liftoff, doubleit, khansole. The optional challenge assignment is: gameofnimm. In section week 3, the problem is marsweight and in week 4 the section problem is highlow.

The last two weeks are graphics and lists and dictionaries."""


CS109_CONTEXT = """About CS109: CS109 is Stanford's introduction to probability for computer scientists, taught winter and fall quarters by Chris Piech and others. The course pairs probability theory and statistics with Python programming. Most students have already taken CS106A/CS106B (Stanford's intro programming sequence) or have equivalent programming background, so the focus is on probabilistic modeling and inference rather than learning to code.

The course is structured around weekly problem sets (psets) that include both written and coding problems all meant to help students better understand probability concepts.
"""


FALCONCODE_CS110_CONTEXT = """About CS110 (FalconCode dataset): CS110 is the introduction-to-computing course at the United States Air Force Academy (USAFA), taken by every cadet regardless of major. The course teaches Python from scratch and is the source of the FalconCode v1 dataset (released by de Freitas, Coffman, de Freitas, Wilson, Weingart at SIGCSE 2023), covering three semesters: Spring 2021, Fall 2021, and Spring 2022.

The course has three problem types, increasing in scope: (1) Fundamental Skills exercises are 1-3 line micro-programs that practice a single concept, (2) Labs are 10-50 line programs that combine several skills (e.g., 'calculate the average of 10 user-provided values'), and (3) Projects are 50-300 line open-ended multi-phase programs that serve as culminating activities. The FalconCode log records discrete submission events (each row = one 'Run'); there are no keystroke-level edits, only the source code state at each submission. Cadets typically submit many times per problem as they iterate toward a passing autograder score.
"""


FALCONCODE_FA21_CURRICULUM = """CS110 Fall 2021 (FalconCode course_id=3) - key labs by topic (subset, ordered roughly by appearance in the term):

  Early console / control flow: lsn4_arrivaltime, lsn4_madlib, lsn4_pointspread, lsn5_skill1/2, lsn6_math, lsn6_skill1/2
  Functions: lsn7_skill1/2, lsn7_atmosphere, lsn7_largest, lsn7_positive
  Lists: lsn8_lists, lsn8_skill1/2, lsn8_fuel, lsn8_roundtrip
  Conditionals / loops: lsn9_practice1-4, lsn11_asteroids, lsn12_skill1/2
  File I/O: lsn14_printchars, lsn15_runways, lsn15_survivors_by_gender, lsn15_titanicfares, lsn15_echo
  2D lists / dictionaries: lsn18_simpledrawing, lsn19_100m, lsn19_golf, lsn20_popularnames, lsn20_unpopularnames
  Capstone graphics labs: lsn21_bouncingball, lsn22_soundboard
  Late-term applied: lsn24_education, lsn24_nasa, lsn24_airspeed, lsn24_mitches
  Capstone projects (use external writeup PDFs, not analyzed in this repo): Skywriter (early), Recon (mid), Airstrike (final)
"""


# Pset -> question_id mapping for CS109 win26. Auto-derived from
# data/cs109/win26/pset*/questions/. Use this when a critic / scorer needs
# to know "is this topic plausible at this point in the course?" — it
# prevents the LLM from confabulating curriculum claims based on its
# training-prior beliefs about CS109.
CS109_WIN26_CURRICULUM = """CS109 Winter 2026 problem set structure (question ids per pset):

  Pset 1: answer_keys__a, answer_keys__b, answer_keys__c, answer_keys__d, bat_ebola, bingo_cards, bitString, captcha, cellphone, color, countingcards, createaproblem, dnaturns, efron_dice, fairRandom, fairRandom__b, hash_even, hash_same, llm_dice, llm_spam, llm_which_language, localization, medical_diagnosis, pizza_party, pizza_party__b, pizza_party__c, randomchoice, randompasswords, robot_paths, scheduling__a, scheduling__b, serendipity, servers, sky_guide, subcipher, sum100, sum100Extra, three_of_a_kind, unique_vectors

  Pset 2: airlines, bingo_cards, bloom_filter, exponential_backoff__a, exponential_backoff__b, ivf, measles_test, parity_binomial, simulate_distributions, whats_random

  Pset 3: algorithmic_art, climate_sensitivity, continuous_practice, exponentials__a, exponentials__b, grab_share, hash_table_poi, hindenbug, poisson_patch, probabilistic_supply_chain, simulate_poi_exp, website_visitors

  Pset 4: algorithmic_analysis, band_donations, bayes_irt, biometric_keystrokes, bivariate_poissons__a, bivariate_poissons__b, bivariate_poissons__c, classmate_birthdays, createaproblem, independent_visitors, joint_size, learning_while_helping, mixing_up_gaussians, multinomial_dice, music_tastes, mutation_clock, normal_transform, probabilistic_supply_chain, program_race, rock_paper_scissors__a, rock_paper_scissors__b, rock_paper_scissors__c, section_assignments__a, section_assignments__b, selling_your_bike__a, selling_your_bike__b, sorted_uniforms, sum_betas, sum_dice, tired_baby, unknown_flips, warmup_beta, web_md

  Pset 5: ab_testing, approx_counting, band_donations, better, code_analysis_dice, code_analysis_flu, decision_tree_entropy, delicate_polling, info_theory_dice, learning_while_helping, linear_regression__b, mle_wind, multinomial_dice, normal_transform, peer_grading, program_race, section_assignments__a, section_assignments__b, sorted_uniforms, sum_betas, sum_dice, warmup_beta, wordle

  Pset 6: ab_testing, ancestry, approx_counting, band_donations, better, code_analysis_dice, code_analysis_flu, decision_tree_entropy, delicate_polling, heart, info_theory_dice, kl_poisson, linear_regression__b, logistic_regression, mle_neg_bin, mle_truncated_normal, mle_wind, normal_transform, peer_grading, program_race, section_assignments__a, section_assignments__b, sum_betas, sum_dice, wordle

  Pset 7: ancestry, calibration, createaproblem, decision_tree_entropy, flo_bayesian, going_viral, heart, hindenbug, linear_regression__a, linear_regression__b, logistic_regression, score_guess, shazam
"""
