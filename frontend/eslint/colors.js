/*
 * Rules for colors and styles.
 *
 * Forbids fixed colors, such as '#fff', 'rgb(0, 0, 0)' or color: 'red', because
 * they ignore the dark and high contrast themes. Take colors from tokens.
 * Forbids class names and styles written outside makeStyles.
 */

const stylesCall = 'CallExpression[callee.name=/^make(Reset|Static)?Styles$/]';
const colorKeyword =
  '/^(transparent|currentcolor|inherit|initial|unset|none|Canvas|CanvasText|LinkText|GrayText|Highlight|HighlightText|ButtonFace|ButtonText|ButtonBorder)$/i';
const shorthandCall = "CallExpression[callee.object.name='shorthands']";

// A hex color, and the CSS around it that tells it apart from text like '#100'.
const hex = String.raw`#([0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})(?![\w-])`;
const borderStyle = 'solid|dashed|dotted|double|groove|ridge|inset|outset';
const cssColor = [
  // The color alone.
  String.raw`^\s*${hex}(\s+!important)?\s*;?\s*$`,
  // After a border style or a length, or before one or another color.
  String.raw`(\b(${borderStyle}|thin|medium|thick)|\d(px|r?em)|(^|\s)0)\s+${hex}`,
  String.raw`^\s*${hex}\s+(\d|#|${borderStyle}|thin|medium|thick)`,
  String.raw`\b(color|background):\s*${hex}`,
  String.raw`gradient\(.*${hex}`,
].join('|');
const colorFunction = String.raw`\b(rgb|hsl|hwb|lab|lch|oklab|oklch|color|color-mix)a?\(`;
const colorMessage = 'Use a color from tokens.';

/** Matches strings and template text that fit the pattern. */
function text(pattern) {
  return `:matches(Literal[value=/${pattern}/i], TemplateElement[value.raw=/${pattern}/i])`;
}

const classMessage = 'Use makeStyles, and join classes with mergeClasses.';
export const styleSyntax = [
  {
    // A link target such as href="#add" is not a color.
    selector: `${text(`${cssColor}|${colorFunction}`)}:not(JSXAttribute[name.name='href'] > Literal)`,
    message: colorMessage,
  },
  {
    // In style code, a hex color counts wherever it is in the string.
    selector: `:matches(${stylesCall}, ${shorthandCall}, JSXAttribute[name.name='style']) ${text(hex)}`,
    message: colorMessage,
  },
  {
    selector: `${stylesCall} Property[key.name=/color$/i] > Literal[value!=${colorKeyword}]`,
    message: colorMessage,
  },
  {
    selector: `${shorthandCall}[callee.property.name=/Color$/] > Literal.arguments[value!=${colorKeyword}]`,
    message: colorMessage,
  },
  {
    // The other shorthands take their color third.
    selector: `${shorthandCall}[callee.property.name=/^(border(Top|Right|Bottom|Left)?|outline|textDecoration)$/] > Literal.arguments:nth-child(3)[value!=${colorKeyword}]`,
    message: colorMessage,
  },
  {
    selector:
      ':matches(Literal[value=/var\\(--/], TemplateElement[value.raw=/var\\(--/])',
    message: 'Use tokens, not theme CSS variables.',
  },
  {
    selector: "JSXAttribute[name.name='className'] > Literal",
    message: classMessage,
  },
  {
    selector:
      "JSXAttribute[name.name='className'] > JSXExpressionContainer > :matches(BinaryExpression, Literal, TemplateLiteral)",
    message: classMessage,
  },
  {
    selector: "JSXAttribute[name.name='style'] Property > Literal.value",
    message: 'Put fixed styles in makeStyles.',
  },
];
