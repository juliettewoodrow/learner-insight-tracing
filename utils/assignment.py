"""
assignment.py -- The CIP assignment briefs, in one place.

Imported by methods that need it in their prompt (task_aware) and by
scorers that show it to the critic. The KHANSOLE brief is a verbatim copy
of the brief used in the apr22 pipeline; do not edit without archiving
the old version in prompt_archives/ first, since every downstream
prompt's cache key depends on this string being byte-identical.
"""

KHANSOLE_ASSIGNMENT_BRIEF = """Implement Khansole Academy—a program that helps other people learn addition! Write a program that randomly generates a simple addition problem for the user, reads in the answer from the user, and then checks to see if they got it right or wrong. More specifically, your program should be able to generate simple addition problems that involve adding two 2-digit integers (i.e., the numbers 10 through 99). The user should be asked for an answer to the generated problem. Your program should determine if the answer was correct or not, and give the user an appropriate message to let them know.

Some students will have an extension where they ask a user to repeatedly answer a question until they get three correct in a row. This was optional. Students will have either the base version or this version. Note that you will be seeing students' code at an early stage, so they may not have implemented all of the features yet. But they should have made some progress from the starter code.

Uses: random.randint, input(), int() conversion, f-strings,
if/elif/else, while or for loops, accumulator variables.
The starter is typically:
    import random
    def main():
        print("Khansole Academy")
        # TODO: your code here
    if __name__ == '__main__':
        main()
"""


QUIZZLET_ASSIGNMENT_BRIEF = """Write a program that loops over a dictionary of words and quizzes the user for their corresponding Spanish translations, keeping count of how many the user gets correct! Separate each question and answer with a blank line to help with visual clarity.

Here is a sample run of the program (user input shown after the question prompt):

What is the Spanish translation for hello? hola
That is correct!

What is the Spanish translation for dog? gato
That is incorrect, the Spanish translation for dog is perro.

... (quizzes user on the rest of the words)
That is correct!

You got 6/8 words correct, come study again soon!

Note that you will be seeing students' code at an early stage, so they may not have implemented all of the features yet. But they should have made some progress from the starter code.

Uses: dict literal with English->Spanish word pairs, for loop over a
dictionary (iterating keys, .items(), or .values()), input(), f-strings or
string concatenation for the question prompt, if/else to compare the
user's answer to the correct translation, an accumulator variable
counting correct answers, and a final summary print.
The starter is typically:
    def main():
        # TODO: your code here
    if __name__ == '__main__':
        main()
"""


STONEMASON_ASSIGNMENT_BRIEF = """Karel has been hired to build the columns in the Temple of Artemis in Efes. There are a set of arches drawn at the top of the world where the stones (represented by beepers) are missing from the columns supporting the arches. Karel must place beepers to fill in the missing column stones.

World setup:
- Karel starts at the bottom-left corner of the world, facing east (right).
- The arches are pre-drawn at the top of the world. The columns supporting them are missing beepers -- Karel's job is to place those beepers.
- Columns are exactly four squares apart, on the 1st, 5th, 9th, and 13th columns.
- Each column is always five units high. So for each of the four column positions, Karel should place beepers in the 5 squares directly below the arch (filling the column from the ground up to where the arch begins).
- When Karel is done, every missing column-stone square should have a beeper, and Karel should finish at the bottom-right of the world.

Pedagogical hints typically given to students:
- Use for loops -- there are multiple opportunities to use for loops in this problem (looping over the 4 columns, and looping over the 5 squares within each column).
- Practice defining functions for code decomposition (e.g. a build_column function that places one column of beepers, plus helpers to move Karel between columns).

This is a Karel-the-robot assignment (CIP weeks 1-2, Karel curriculum). Students write Python that controls Karel using commands like move(), turn_left(), turn_right(), put_beeper(), and helper predicates like front_is_clear(). Note that you will be seeing students' code at an early stage, so they may not have implemented all of the features yet. But they should have made some progress from the starter code.

Common building blocks used:
- def main(): with run_karel_program() or equivalent at the bottom.
- Helper functions (e.g. build_column, move_to_next_column, turn_right).
- for loops over range(5) for the column height and range(4) for the column count.
- Karel primitives: move(), turn_left(), put_beeper(), and student-defined turn_right() (since Karel only has turn_left natively).
The starter is typically:
    from karel.stanfordkarel import *

    def main():
        # TODO: your code here

    if __name__ == '__main__':
        run_karel_program()
"""
