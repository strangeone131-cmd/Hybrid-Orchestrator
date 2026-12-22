# Level 1 design document: low_letters
Made from the author's design document design.md (37 rules R1.1-R8.3) and their answers.
Source tags in [ ]: R = a rule of the author's document, Q = an answer of the author, P = a proposal of Claude
(becomes decided when the author approves this document). Code removes the tags before a model sees a chapter.
Version 2 (2026-12-12, CR 137): C3's Uses line names w and h (C1); version 1 left them out.
Version 3 (2026-12-12): from the cold run of the level 2 prompt - C2's Uses names its items and C2 provides nothing
to other chapters; C3 and C4 provide their step to C2; C1 gives w and h to C3 and C4 only; C3.4 says how S.8 and S.9
hold in phase 1; C4's acceptance counts ticks and spells out the box sizes.

## S Shared (sent with every chapter)
Purpose: the facts every chapter uses. Only this section defines them; a chapter uses them and never redefines them.
S.1 The program is a C# .NET 8 Windows Forms program. [Q1]
S.2 Overview: a window shows the letters A, B, C and D in its four corners. In phase 1 every letter moves clockwise to
    the next corner, then all wait 5 seconds. In phase 2 every letter moves to the centre of the window, where the
    four form a small block, then all wait 5 seconds and the program closes. [R1.1-R1.6]
S.3 Coordinates are pixels of the drawing area (the inside of the window, without title bar and borders): x is
    counted across from the left edge, y is counted down from the top edge; (0,0) is the top-left corner. [Q2, Q3]
S.4 The letters are A, B, C and D. All four use ONE common box size, w pixels wide and h pixels high (chapter C1
    measures it; w and h are even numbers). A letter's position is the CENTRE of its box. [Q4, Q5, P]
S.5 The corner points: A (100,100) top left; B (700,100) top right; C (700,700) bottom right; D (100,700) bottom
    left. [R3.1-R3.4, Q3]
S.6 A step: every 0.1 seconds a moving letter makes one step. On each axis a step moves 0 or 10 pixels, so a
    diagonal step is 10 across and 10 down or up. A step moves less than 10 pixels on an axis only to land exactly
    on the target's coordinate on that axis. [R1.2, R1.3, R4.1, R4.4, Q7]
S.7 All four letters move at the same time: in each tick every letter that is moving makes its step. [Q7]
S.8 No touching: two letters are apart only when their centres are MORE than w apart across OR MORE than h apart
    down/up. At every moment (at the start, after every step, at the end) every two letters are apart: no letter
    ever overlaps or touches another. [R1.5, R4.3, R4.5, R6.6, Q6, Q10]
S.9 Inside the window: a letter's whole box stays inside the drawing area at all times: w/2 <= x <= 800 - w/2 and
    h/2 <= y <= 800 - h/2. [Q10]

## C1 Window and drawing
Purpose: the window, the letters on it, and the box size.
C1.1 The drawing area is exactly 800 x 800 pixels; the window has a fixed size and cannot be resized. [R1.1, R2.1, Q2]
C1.2 The background is black; the letters A, B, C and D are white. [R1.1, R2.1]
C1.3 Every redraw shows each letter once, at its current position; the old image is gone (no trail). [R4.2, R4.6]
C1.4 Letters are always drawn upright: they move from place to place, they never turn. [P]
C1.5 The box size: the developer picks a clearly readable font and size; the program measures the box of each of
     the four letters in that font, takes the largest width and the largest height, and rounds each up to an even
     number: that is w x h. It is measured, never guessed, and it must be at most 200 x 200 pixels (so a letter at
     a corner point fits inside the window, S.9). [R8.1, R8.2, Q5, P]
C1.6 Closing the window by hand ends the program cleanly at any time. [Q2]
Uses: S.3-S.5, S.9. Provides: w and h (to C3, C4); a redraw of the four letters at given positions (to C2).
Open for the developer: the font and size (C1.5). Must still hold: readable, measured, even, at most 200 x 200.
Acceptance: the window opens with an 800 x 800 black drawing area and the four white letters at the corner points
(S.5); w and h are even, measured from the font, at most 200; a redraw after a position change leaves no trail.

## C2 Run order and timing
Purpose: the order of the whole run and its clock.
C2.1 When the window is shown, the letters stand at their corner points (S.5) and phase 1 (C3) starts; its first
     step comes 0.1 seconds later. [R1.1, R1.2, P]
C2.2 One tick every 0.1 seconds: every moving letter makes its step (S.6, S.7), then the window redraws (C1.3). [R1.2, Q7]
C2.3 When all four letters have finished phase 1, nothing moves for 5 seconds; then phase 2 (C4) starts. [R1.2, R5.3, Q8]
C2.4 When all four letters have finished phase 2, nothing moves for 5 seconds; then the program closes. [R1.6, R7.1]
Uses: C1 (the window and its redraw), C3 (the phase 1 step of the four letters and "phase 1 finished"), C4 (the
phase 2 step of the four letters and "phase 2 finished"). Provides: nothing to other chapters (C2 is the run itself).
Acceptance: a run of the movement logic without the window gives, in order: phase 1 in 60 ticks, 5 seconds with no
movement, phase 2 until all four are on target, 5 seconds with no movement, then the close - once.

## C3 Phase 1: one step clockwise
Purpose: each letter moves to the next corner, clockwise.
C3.1 A moves to (700,100), B to (700,700), C to (100,700), D to (100,100): each to the corner point of the next
     letter, clockwise. [R1.2, R4.1, R5.1, Q3]
C3.2 Each moves in a straight line along the window's edge, 10 pixels per step (S.6); the distance is 600 pixels,
     so every letter arrives after exactly 60 steps, all four in the same tick. [R4.1, Q8]
C3.3 There each letter stops. [R5.2]
C3.4 S.8 and S.9 hold at every step: the paths of C3.1 and C3.2 keep them, and the logic checks them after every
     step. [R4.3]
Uses: S.3-S.9, w and h (C1). Provides: the phase 1 step of the four letters and "phase 1 finished" (to C2); the
letters at their new corners (to C4).
Acceptance: the logic, run without the window: after step k (1 to 60) each letter has moved 10 x k pixels toward its
new corner and nothing else; after step 60 all four are exactly on their new corners; S.8 and S.9 hold at every
step; no step is longer than 10 pixels on an axis.

## C4 Phase 2: to the centre
Purpose: the four letters move from their new corners to a block around the centre (400,400).
C4.1 Start: A at (700,100), B at (700,700), C at (100,700), D at (100,100) - where phase 1 left them. [R4.4, C3.1]
C4.2 The block: the four boxes stand around (400,400) in the letters' ORIGINAL order - A top left, B top right,
     C bottom right, D bottom left - so the block reads AB above DC. [R1.3, R1.8, R1.9, R4.4, R4.7-R4.9, R6.1-R6.5]
C4.3 The targets (centres), with a gap of exactly 10 pixels between neighbouring boxes and the middle of the block
     exactly at (400,400): A (395 - w/2, 395 - h/2); B (405 + w/2, 395 - h/2); C (405 + w/2, 405 + h/2);
     D (395 - w/2, 405 + h/2). [R1.4, R1.7, Q4, Q6]
C4.4 The way: each letter moves diagonally toward its target until one axis matches the target, then straight along
     the other axis (S.6). [R4.4, Q9]
C4.5 Avoiding: when a letter's next step would break S.8 or S.9, it tries another step that still brings it closer
     to its target. If there is none, it may wait (no step this tick) or step sideways or away from its target to
     get round. [R1.5, R6.7, Q11]
C4.6 Priority: when two letters need the same space, the order A, B, C, D decides: the earlier letter goes, the later
     one waits or goes round. Letters waiting on each other for ever are a failure. [Q11]
C4.7 Phase 2 is finished when all four letters are exactly on their targets. [R7.1, R4.7]
C4.8 The movement has no chance in it: the same box size always gives the same run. [P]
Uses: S.3-S.9, w and h (C1), the positions after phase 1 (C3). Provides: the phase 2 step of the four letters and
"phase 2 finished" (to C2).
Open for the developer: how a letter avoids the others (the method behind C4.5 and C4.6). [R8.3]
Must still hold: S.6-S.9 at every step; the priority C4.6; every letter reaches its target; no endless waiting.
Acceptance: the logic, run without the window, with the real box size AND at least three other box sizes (w and h
each an even number from 20 to 200, both included; w and h may differ): S.6-S.9 hold at every step; all four end
exactly on the targets of C4.3 (block middle at (400,400), gaps of 10 pixels); phase 2 ends within 1000 ticks [P];
the same box size gives the same run twice.
