/*
 * Rules for colors and styles.
 *
 * Forbids fixed colors, such as '#fff', 'rgb(0, 0, 0)' or color: 'red', and
 * theme CSS variables, because colors come from tokens, which follow the dark
 * and high contrast themes. Forbids class names and styles written outside
 * makeStyles, which keeps styling in one place.
 */
import {fixedColor, hex} from './color-patterns.js';

const useToken = 'Use a color from tokens.';
const useMakeStyles = 'Use makeStyles, and join classes with mergeClasses.';

// Where styles are written.
const stylesCall = 'CallExpression[callee.name=/^make(Reset|Static)?Styles$/]';
const shorthandCall = "CallExpression[callee.object.name='shorthands']";
const styleAttribute = "JSXAttribute[name.name='style']";

// Words that name no fixed color.
const colorKeyword =
  '/^(transparent|currentcolor|inherit|initial|unset|none|Canvas|CanvasText|LinkText|GrayText|Highlight|HighlightText|ButtonFace|ButtonText|ButtonBorder)$/i';

/** Matches strings and template text that fit the pattern. */
function text(pattern) {
  return `:matches(Literal[value=/${pattern}/i], TemplateElement[value.raw=/${pattern}/i])`;
}

const colorInAnyString = {
  // A link target such as href="#add" is not a color.
  selector: `${text(fixedColor)}:not(JSXAttribute[name.name='href'] > Literal)`,
  message: useToken,
};
const hexAnywhereInStyles = {
  selector: `:matches(${stylesCall}, ${shorthandCall}, ${styleAttribute}) ${text(hex)}`,
  message: useToken,
};
const namedColorInProperty = {
  selector: `${stylesCall} Property[key.name=/color$/i] > Literal[value!=${colorKeyword}]`,
  message: useToken,
};
const namedColorInColorShorthand = {
  selector: `${shorthandCall}[callee.property.name=/Color$/] > Literal.arguments[value!=${colorKeyword}]`,
  message: useToken,
};
const namedColorAsThirdArgument = {
  // The other shorthands take their color third.
  selector: `${shorthandCall}[callee.property.name=/^(border(Top|Right|Bottom|Left)?|outline|textDecoration)$/] > Literal.arguments:nth-child(3)[value!=${colorKeyword}]`,
  message: useToken,
};
const themeVariable = {
  selector:
    ':matches(Literal[value=/var\\(--/], TemplateElement[value.raw=/var\\(--/])',
  message: 'Use tokens, not theme CSS variables.',
};
const writtenClassName = {
  selector: "JSXAttribute[name.name='className'] > Literal",
  message: useMakeStyles,
};
const builtClassName = {
  selector:
    "JSXAttribute[name.name='className'] > JSXExpressionContainer > :matches(BinaryExpression, Literal, TemplateLiteral)",
  message: useMakeStyles,
};
const fixedInlineStyle = {
  selector: `${styleAttribute} Property > Literal.value`,
  message: 'Put fixed styles in makeStyles.',
};

export const styleSyntax = [
  colorInAnyString,
  hexAnywhereInStyles,
  namedColorInProperty,
  namedColorInColorShorthand,
  namedColorAsThirdArgument,
  themeVariable,
  writtenClassName,
  builtClassName,
  fixedInlineStyle,
];

export function styleSyntaxAllowing(color) {
  return styleSyntax.map(({selector, message}) => ({
    selector: `${selector}:not([value="${color}"])`,
    message,
  }));
}
