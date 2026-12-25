/*
 * Recognizes a fixed color written in a string.
 *
 * eslint/colors.js forbids these colors, and handles named colors such as 'red'
 * itself. A hex color counts when it is the whole string or has CSS around it,
 * so that text such as 'Invoice #100' stays allowed. fixedColor, at the end,
 * lists the ways to write a color. The other names are parts of them.
 */

export const hex = String.raw`#([0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})(?![\w-])`;

const borderStyle = 'solid|dashed|dotted|double|groove|ridge|inset|outset';
const widthWord = 'thin|medium|thick';

// '#fff', also with !important or a semicolon.
const hexAlone = String.raw`^\s*${hex}(\s+!important)?\s*;?\s*$`;

// 'solid #fff', 'thin #fff', '2px #fff' and '0 #fff'.
const styleOrWidthWord = String.raw`\b(${borderStyle}|${widthWord})`;
const length = String.raw`\d(px|r?em)`;
const zero = String.raw`(^|\s)0`;
const hexAfterBorderPart = String.raw`(${styleOrWidthWord}|${length}|${zero})\s+${hex}`;

// '#fff 1px', '#fff solid', '#fff thin' and '#fff #000'.
const hexBeforeBorderPartOrColor = String.raw`^\s*${hex}\s+(\d|#|${borderStyle}|${widthWord})`;

// 'color: #fff' and 'background: #fff'.
const hexAfterColorProperty = String.raw`\b(color|background):\s*${hex}`;

// 'linear-gradient(90deg, #fff, #000)'.
const hexInGradient = String.raw`gradient\(.*${hex}`;

// 'rgb(0, 0, 0)', 'oklch(...)' and the like.
const colorFunction = String.raw`\b(rgb|hsl|hwb|lab|lch|oklab|oklch|color|color-mix)a?\(`;

export const fixedColor = [
  hexAlone,
  hexAfterBorderPart,
  hexBeforeBorderPartOrColor,
  hexAfterColorProperty,
  hexInGradient,
  colorFunction,
].join('|');
