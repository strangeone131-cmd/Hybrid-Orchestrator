# Hybrid Orchestrator

**How much of a program can a small AI build on a home computer?** This project set out to have a small local AI model
plan and write a whole program by itself, under strict control. It couldn't do the whole job. With a project lead and a
large AI doing the planning, it wrote all the code of a working Windows program.

**[See the one-page demo](https://strangeone131-cmd.github.io/Hybrid-Orchestrator/showcase/low_letters/demo.html)**: who did what, what worked and what didn't.

<img src="showcase/low_letters/images/letters.svg" alt="Replay of the finished program: four letters move round the window, then diagonally into the centre without touching" width="320">

*A replay of the finished program's own movements, with the two 5-second waits shortened.*

## In short

| | |
|---|---|
| **The question** | Can a small AI model on one 12 GB graphics card run a software project from design to working code? |
| **The answer** | Not on its own. It writes small, clearly described parts well. It could not reliably plan the program or solve its hardest puzzle. |
| **The result** | A working program in 17 parts. All 17 run on the small model's code; 14 were right on the first try. |
| **The hardest puzzle** | Asked to design the letters' way round each other in one piece, the small model succeeded in 1 of 46 attempts. |
| **The proof** | All 8,281 allowed letter sizes were checked: no two letters ever touch, and all four arrive. |
| **Project lead's role** | Wrote the design, answered the open questions, approved the plan and the file changes (one overnight session ran on a go-ahead given in advance), caught a fault that the tests had missed, and decided when to stop. |

## Who did what

Three parties: the **project lead** (a person), **Claude** (a large cloud AI) and **Pinky** (the small local model, Qwen4,
on a home Linux machine).

| Step | Done by |
|---|---|
| The design | Project lead |
| The plan | Project lead and Claude |
| The hardest puzzle | Project lead and Claude |
| Splitting it into parts | 12 by Pinky, 5 by Claude |
| Connections and tests | Claude |
| Instructions for each part | 15 by Pinky, 2 by Claude |
| The code | All by Pinky |

![Project tree: who did the design, the plan, each part, its instructions and its code](showcase/low_letters/images/tree.svg)

<details>
<summary>All 17 parts as a table</summary>

| Part | What it does | Defined by | Instructions by | Code by | Code tries |
|---|---|---|---|---|---|
| Window | Opens the black 800 x 800 window | Pinky | Pinky | Pinky | 1 |
| Letter size | Measures the letters, so nothing is guessed | Pinky | Pinky | Pinky | 1 |
| Letter drawing | Draws the four letters without leaving a trail | Pinky | Pinky | Pinky | 1 |
| Clock | Ticks ten times a second | Pinky | Pinky | Pinky | 1 |
| Order of the run | Decides when to move, wait and close | Pinky | Pinky | Pinky | 1 |
| Start of program | Connects all the parts and runs them | Claude | Claude | Pinky | 4 |
| Phase 1 step | Moves each letter one step clockwise | Pinky | Pinky | Pinky | 1 |
| Phase 1 check | Checks that no letters touch or leave the window | Pinky | Pinky | Pinky | 1 |
| Starting places | Gives the places where phase 2 begins | Pinky | Pinky | Pinky | 1 |
| Target places | Works out each letter's spot in the centre | Pinky | Pinky | Pinky | 1 |
| Wanted step | Gives the step a letter would like to take | Pinky | Pinky | Pinky | 1 |
| Is a place free | Checks a place against the other letters | Claude | Pinky | Pinky | 1 |
| Allowed steps | Lists every step a letter may take | Claude | Pinky | Pinky | 1 |
| Best way finder | Finds the shortest safe way to the centre | Claude | Claude | Pinky | 8 |
| Plan for all four | Plans the four letters one after another | Claude | Pinky | Pinky | 1 |
| Phase 2 step | Moves all four letters along their ways | Pinky | Pinky | Pinky | 2 |
| Phase 2 end | Says when all four have arrived | Pinky | Pinky | Pinky | 1 |

Three of Pinky's phase 2 parts (starting places, phase 2 step, phase 2 end) were reworded by Claude after the route was
corrected.

</details>

## What went wrong, and what was done about it

- **Every test passed, and it was still wrong.** Claude's first route sent the letters back to their old corners before
  moving in. Its tests agreed, because they checked Claude's own plan. The project lead watched the program run and saw it
  was not what the design asked for. The route was redone (40 steps, down from 87) and the tests now check the design.
- **The start of the program failed three times** from the small model's own instructions; twice it skipped a 5-second
  wait. With Claude's instructions it was right on the first try.
- **The best way finder took eight tries.** Two of them were first refused by a safety filter that was too strict. That was
  unfair, so the filter was corrected and both were tested properly (they still failed, on a naming mistake). The rule for
  the route was then made clearer, and the small model got it right on its second try after that.

## What this does and does not show

- The two results above are not equal tests. For the 17 parts, the method, the connections and the tests had already been
  worked out for the small model. That preparation is the work it still needs someone else to do.
- This is one small program and one run. It shows where the limits were here, not a general score.
- The final 17 parts were made with this project's trial scripts, not with one unbroken run of the main engine.
- The project stops here on purpose: once the limits were clear, the medium and hard test projects were not started.

## Run the program

You need Windows 10 or 11 and the [.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0). From the main folder:

```
dotnet run --project showcase/low_letters/program
```

It opens a window, runs for about 22 seconds and closes by itself. To repeat the checks (Python 3 is also needed):

```
cd showcase/low_letters/tests
python tf.py SafePlace,StepOptions,WayFinder,WayPlanner,Phase2Run,Phase2Finish - quick
python tf.py Phase2Run every all_sizes
```

The second check tries all 8,281 letter sizes.

## Where to look

| To see | Open |
|---|---|
| The one-page demo | [the live demo page](https://strangeone131-cmd.github.io/Hybrid-Orchestrator/showcase/low_letters/demo.html) |
| The original design, as the project lead wrote it | [showcase/low_letters/design.md](showcase/low_letters/design.md) |
| The approved plan | [showcase/low_letters/plan.md](showcase/low_letters/plan.md) |
| The finished program | [showcase/low_letters/program](showcase/low_letters/program) |
| The tests | [showcase/low_letters/tests](showcase/low_letters/tests) (`ref` holds Claude's own version, used only to test the tests) |
| Every instruction, answer and failure of the final run | [showcase/low_letters/records](showcase/low_letters/records) |
| How the orchestrator itself works, and its controls | [docs/how_the_orchestrator_works.md](docs/how_the_orchestrator_works.md) |

## How the work was controlled

- File changes are requested, approved by the project lead, backed up and logged: more than 180 numbered changes so far.
  One overnight session ran on a go-ahead the project lead gave in advance.
- The log refuses edits and deletions, and a chain of fingerprints shows any tampering.
- Generated code is checked for forbidden actions, then built and tested, before it is accepted.
- Private data (network addresses, keys, logs) stays outside this repository. The records shown here are cleaned copies.

## License

MIT - see `LICENSE`. Programs produced with the orchestrator are not covered by this license.
