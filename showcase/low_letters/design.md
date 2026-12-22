## 1. Purpose
Program will open a Window frames of 800x800 black background and at 4 points in the window will have the letters A,B,C,D each in their corner in white.  These letters will rotate around the window to the next letters position at a rate of 10 pixels per 0.1seconds where it will stop at that position for 5 seconds.  then the letter will move at a rate of 10 pixels per 0.1seconds to a position related to 400x400 where the letters will be in there original A,B,C,D layout. but next to the 400x400 position offset by the dimensions of the letter. during their move no letter can over lap another and if it were to run into another letter it would try a different direction to get closer to its destination. once all letters are in the final location the program will wait 5 seconds and then close.
the positions of the final letter should be as shown below with the middle of the 4 letters be at the 400x400 position.
AB.
DC.

## 2. Window.
800x800 window with black background and white letters.

## 3. Letters and starting positions.
A = top left(100x100).
B = top right(100x700).
C = Bottom right(700x700).
D = Bottom left(700x100).

## 4. Movement rules (all phases).
phase 1:
each letter will move clockwise to its next letters starting location at a rate of 10 pixels per 0.1 seconds. this movement will remove the old letter and replace with the new letter of the same letter at the new location. no letter should ever overlap any other letter.
Phase 2:
each letter will move to a location offset from 400x400 to position that letter next to 400x400 in the position in relation to its original starting location(A = top left)(B=top right)(C=bottom right)(D=bottom left) even thought they start from the next corner to where they originally started from(moving diagonally until they cannot) at a rate of 10 pixels per 0.1 seconds.  no letter may overwrite and other and will avoid the other letters on its way to its destination.  this movement will remove the old letter and replace with a new letter of the same letter.
at the end of this movement the letters should surround the 400x400 point in a formation listed in the next two lines.
AB.
DC.

## 5. Phase 1: one step clockwise.
each letter is going to the next letters point.  and then stops. when all letters reach the that point the program waits 5 seconds and then goes to phase 2.


## 6. Phase 2: to the centre.
target point = 400x400.
A=top left of the target point.
B=top right of the target point.
C=bottom right of the target point.
D=bottom left of the target point.
No letter shall overwrite of 'collide' with another letter on its way to its destination.  each letter will change direction to try to get closer to its point. 


## 7. End.
when all letters have reached the destination during phase 2 the program will wait 5 seconds and then close.

## 8. Left to the developer.
the author(me) does not know the size of the letters and therefore cannot provide details on the points that the letters are going to go to in regards to phase 2.  the author cannot know the size of the letters for the checks required to test if a letter will 'collide' with another letter. the author does NOT know which direction the letter needs to go in order to avoid a 'collision' and continue its path to the destination.
