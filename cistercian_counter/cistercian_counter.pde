/**
 * Runic Numeral System – Composite Glyph Generator (0 to 9999)
 *
 * This Processing sketch renders numbers 0 to 9999 as composite Cistercian-style
 * runic glyphs. Each number is decomposed into four digits (thousands, hundreds,
 * tens, ones), and each digit is rendered in one quadrant around a central
 * vertical stem.
 *
 * Each quadrant is built from 5 segments drawn as rectangles:
 *   - "Off" segments are rendered in white at 50% opacity.
 *   - "On" segments are rendered in black at 100% opacity.
 *
 * The two diagonal segments are split into two smaller rectangles with a small
 * center gap. Z-order draws off segments first, then on segments.
 *
 * Quadrant flips:
 *   - Upper Right (ones): drawn normally.
 *   - Upper Left (tens): flipped horizontally.
 *   - Lower Right (hundreds): flipped vertically.
 *   - Lower Left (thousands): flipped both horizontally and vertically.
 *
 * A central vertical stem (8 pixels wide) spans the full vertical extent of
 * the composite glyph. The sketch saves each frame as a PNG.
 */

// -------------------------------
// Global Settings and Constants
// -------------------------------
int minNumber = 0;                 // Minimum number to render (0 to 9999)
int maxNumber = 9999;              // Maximum number to render (0 to 9999)
int currentNumber;

int canvasWidth = 250;
int canvasHeight = 250;
String exportFolder = "../frames"; // Saves to frames/ in the repository root
int fps = 10;

final float QUAD_OFFSET_X = 35;
final float QUAD_OFFSET_Y = 60;
final float SEGMENT_LENGTH = 80;
final float DIAGONAL_LENGTH = 100;
final float SEGMENT_THICKNESS = 8;
final float SEGMENT_HALF_SPAN = 35;
final float SPLIT_GAP = 4;

// -------------------------------
// Segment Definition
// -------------------------------
// A Segment is defined by its offset (relative to quadrant center),
// its width (length), height (thickness), rotation angle, and whether
// it is drawn split across its midpoint.
class Segment {
  float offsetX, offsetY;  // Position offset relative to quadrant center
  float w, h;              // w = length; h = thickness
  float angle;             // Rotation angle in radians
  boolean isSplit;         // True for split diagonal cross segments

  Segment(float offsetX, float offsetY, float w, float h, float angle, boolean isSplit) {
    this.offsetX = offsetX;
    this.offsetY = offsetY;
    this.w = w;
    this.h = h;
    this.angle = angle;
    this.isSplit = isSplit;
  }
}

// 5 segments per quadrant.
Segment[] segments = new Segment[5];

void initSegments() {
  // Extended dimensions so that endpoints meet or slightly overlap.
  // Segment A: Top horizontal line ("1")
  segments[0] = new Segment(0, -SEGMENT_HALF_SPAN, SEGMENT_LENGTH, SEGMENT_THICKNESS, 0, false);
  // Segment B: Bottom horizontal line ("2")
  segments[1] = new Segment(0, SEGMENT_HALF_SPAN, SEGMENT_LENGTH, SEGMENT_THICKNESS, 0, false);
  // Segment C: Diagonal from upper left to lower right ("3")
  segments[2] = new Segment(0, 0, DIAGONAL_LENGTH, SEGMENT_THICKNESS, radians(45), true);
  // Segment D: Diagonal from lower left to upper right ("4")
  segments[3] = new Segment(0, 0, DIAGONAL_LENGTH, SEGMENT_THICKNESS, radians(-45), true);
  // Segment E: Right vertical line ("6")
  segments[4] = new Segment(SEGMENT_HALF_SPAN, 0, SEGMENT_THICKNESS, SEGMENT_LENGTH, 0, false);
}

// -------------------------------
// Rune Patterns for Digits 0–9
// -------------------------------
// Each digit is represented by a boolean[5] array for segments A–E.
// For digit 0, all segments are off.
boolean[][] runePatterns = new boolean[10][];

void initRunePatterns() {
  runePatterns[0] = new boolean[] { false, false, false, false, false };  // 0: None
  runePatterns[1] = new boolean[] { true,  false, false, false, false };  // 1: A
  runePatterns[2] = new boolean[] { false, true,  false, false, false };  // 2: B
  runePatterns[3] = new boolean[] { false, false, true,  false, false };  // 3: C
  runePatterns[4] = new boolean[] { false, false, false, true,  false };  // 4: D
  runePatterns[5] = new boolean[] { true,  false, false, true,  false };  // 5: A + D
  runePatterns[6] = new boolean[] { false, false, false, false, true  };  // 6: E
  runePatterns[7] = new boolean[] { true,  false, false, false, true  };  // 7: A + E
  runePatterns[8] = new boolean[] { false, true,  false, false, true  };  // 8: B + E
  runePatterns[9] = new boolean[] { true,  true,  false, false, true  };  // 9: A + B + E
}

// -------------------------------
// Processing Setup and Draw Loop
// -------------------------------
void settings() {
  size(canvasWidth, canvasHeight);
  pixelDensity(displayDensity());
}

void setup() {
  currentNumber = minNumber;
  new File(sketchPath(exportFolder)).mkdirs();
  frameRate(fps);
  rectMode(CENTER);
  stroke(255);
  strokeWeight(0);

  initSegments();
  initRunePatterns();
}

void draw() {
  background(255);

  // Draw the composite rune for the current number.
  drawCompositeGlyph(currentNumber);

  // Draw the central vertical stem spanning the full height of both quadrant rows.
  float stemHalfHeight = QUAD_OFFSET_Y + SEGMENT_LENGTH / 2.0;
  float stemHeight = stemHalfHeight * 2.0;
  pushStyle();
    fill(0);
    noStroke();
    rect(width / 2.0, height / 2.0, SEGMENT_THICKNESS, stemHeight);
  popStyle();

  // Save the current frame as a PNG.
  saveFrame(exportFolder + "/num_" + nf(currentNumber, 4) + ".png");
  println("Rendered number: " + currentNumber);

  currentNumber++;
  if (currentNumber > maxNumber) {
    println("Done generating symbols up to " + maxNumber + ".");
    exit();
  }
}

// -------------------------------
// Drawing Functions
// -------------------------------

void applySegmentFill(boolean on) {
  if (on) {
    fill(0, 255);       // Black, fully opaque
  } else {
    fill(255, 128);     // White, 50% opacity
  }
}

// Draws a single segment as a rectangle (or two split rectangles for diagonals).
void drawSegment(Segment s, boolean on) {
  pushMatrix();
    translate(s.offsetX, s.offsetY);
    rotate(s.angle);
    if (s.isSplit) {
      drawSplitSegment(s, on);
    } else {
      applySegmentFill(on);
      rect(0, 0, s.w, s.h);
    }
  popMatrix();
}

// Draws a split segment as two smaller rectangles separated by SPLIT_GAP.
void drawSplitSegment(Segment s, boolean on) {
  float halfLength = s.w / 2.0;
  float partLength = halfLength - SPLIT_GAP / 2.0;
  float partCenter = (halfLength + SPLIT_GAP / 2.0) / 2.0;

  applySegmentFill(on);
  rect(-partCenter, 0, partLength, s.h);
  rect(partCenter, 0, partLength, s.h);
}

// Draws the rune for a single digit in one quadrant.
// The quadrant is centered at (offsetX, offsetY) relative to the composite glyph center.
// Z-order: first draw off segments, then on segments.
void drawQuadrant(int digit, float offsetX, float offsetY) {
  pushMatrix();
    translate(offsetX, offsetY);
    // First pass: draw off segments.
    for (int i = 0; i < segments.length; i++) {
      if (!runePatterns[digit][i]) {
        drawSegment(segments[i], false);
      }
    }
    // Second pass: draw on segments.
    for (int i = 0; i < segments.length; i++) {
      if (runePatterns[digit][i]) {
        drawSegment(segments[i], true);
      }
    }
  popMatrix();
}

// Draws the composite rune for the given number (0–9999).
// Quadrant arrangement:
//   - Upper Right (ones): drawn normally.
//   - Upper Left (tens): flipped horizontally.
//   - Lower Right (hundreds): flipped vertically.
//   - Lower Left (thousands): flipped both horizontally and vertically.
void drawCompositeGlyph(int number) {
  int ones = number % 10;
  int tens = (number / 10) % 10;
  int hundreds = (number / 100) % 10;
  int thousands = (number / 1000) % 10;

  pushMatrix();
    // Translate composite glyph to canvas center.
    translate(width / 2.0, height / 2.0);

    // Upper Right quadrant (ones) – drawn normally.
    drawQuadrant(ones, QUAD_OFFSET_X, -QUAD_OFFSET_Y);

    // Upper Left quadrant (tens) – flipped horizontally.
    pushMatrix();
      translate(-QUAD_OFFSET_X, -QUAD_OFFSET_Y);
      scale(-1, 1);
      drawQuadrant(tens, 0, 0);
    popMatrix();

    // Lower Right quadrant (hundreds) – flipped vertically.
    pushMatrix();
      translate(QUAD_OFFSET_X, QUAD_OFFSET_Y);
      scale(1, -1);
      drawQuadrant(hundreds, 0, 0);
    popMatrix();

    // Lower Left quadrant (thousands) – flipped both horizontally and vertically.
    pushMatrix();
      translate(-QUAD_OFFSET_X, QUAD_OFFSET_Y);
      scale(-1, -1);
      drawQuadrant(thousands, 0, 0);
    popMatrix();
  popMatrix();
}
