/*
 * Rules for what components render.
 *
 * Forbids a Fluent button or field that screen readers cannot name. Forbids
 * writing HTML as text, which can run a script from a file name or an answer.
 * Forbids React code in lib/, which holds code that needs no React.
 */

function lacksAttribute(names) {
  return `:not(:has(> :matches(JSXSpreadAttribute, JSXAttribute[name.name=/^(${names})$/])))`;
}

const labelTooltip =
  "JSXElement:has(> JSXOpeningElement[name.name='Tooltip']:has(> JSXAttribute[name.name='relationship'][value.value='label']))";
// Fluent's own buttons. A component of the application names itself.
const fluentButton =
  '/^(Breadcrumb|Carousel|CarouselAutoplay|CarouselNav|CarouselNavImage|Compound|Info|Menu|Split|TagPicker|TeachingPopoverCarouselNav|Toggle|Toolbar|ToolbarRadio|ToolbarToggle)?Button$/';
export const fluentNameSyntax = [
  {
    selector: `JSXOpeningElement[selfClosing=true][name.name=${fluentButton}]${lacksAttribute('aria-label|aria-labelledby|children')}:not(${labelTooltip} > JSXElement > JSXOpeningElement)`,
    message: 'Name an icon-only button with aria-label or a label Tooltip.',
  },
  {
    selector: `JSXOpeningElement[name.name=/^(Combobox|Dropdown|Input|SearchBox|Select|Slider|SpinButton|Textarea)$/]${lacksAttribute('aria-label|aria-labelledby|id')}:not(JSXElement[openingElement.name.name=/^(Field|Label|label)$/] JSXOpeningElement)`,
    message: 'Name this control with Field, a label or aria-label.',
  },
];

export const htmlProperties = [
  'innerHTML',
  'insertAdjacentHTML',
  'outerHTML',
  'srcdoc',
].map((property) => ({property, message: 'Render text with React.'}));

export const noReactCode = {
  selector: 'JSXElement, JSXFragment',
  message: 'lib/ has no React code.',
};
