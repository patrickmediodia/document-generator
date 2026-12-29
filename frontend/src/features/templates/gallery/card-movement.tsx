/*
 * Moves the gallery smoothly when a card leaves or comes back: the card that
 * leaves fades, the others make room, and nothing waits for any of it.
 */
import {motionTokens} from '@fluentui/react-components';
import {Component} from 'react';
import type {RefObject} from 'react';

import {cardLinkId} from './card-link-id';
import type {GalleryMessage} from '../messages/gallery-message';

const {durationFast, durationNormal, durationGentle, durationSlow} =
  motionTokens;
const {curveDecelerateMid: settle, curveEasyEase: ease} = motionTokens;
/** The wait before the others move, while a card that leaves fades. */
const cardDelay = 80;
/** The wait before a new message shows, while the page makes room for it. */
const messageDelay = 120;
/** The wait before a card that comes back shows, while the others make room. */
const returnDelay = 100;
const small = 'scale(0.92)';
/**
 * A card that fades in lies over others that are still seen there, so it takes
 * no click until halfway, when it can be seen itself.
 */
const unseen = {opacity: 0, pointerEvents: 'none'};
const seen = {opacity: 1, pointerEvents: 'auto'};

interface Result {
  id: number;
  message: GalleryMessage | undefined;
}

/** A card's place on screen, and in its grid. */
interface Place {
  rect: DOMRect;
  x: number;
  y: number;
}

/** Where things were just before the page changed. */
interface Before {
  hadMessage: boolean;
  page: DOMRect;
  /** The tops of the page's own children, from the top of the page. */
  blocks: Map<Element, number>;
  cards: Map<Element, Place>;
}

interface Movement {
  element: Element;
  frames: Keyframe[];
  timing: KeyframeAnimationOptions;
}

/** Whether a new message says that a card has left or come back. */
function tellsOfMove(next: Result, last: Result): boolean {
  return next.id !== last.id && next.message?.movesCards === true;
}

function placesOf(page: Element): Map<Element, Place> {
  const grid = page.querySelector(':scope > ul');
  if (!grid) {
    return new Map();
  }
  const origin = grid.getBoundingClientRect();
  return new Map(
    [...grid.children].map((card) => {
      const rect = card.getBoundingClientRect();
      const [x, y] = [rect.left - origin.left, rect.top - origin.top];
      return [card, {rect, x, y}];
    }),
  );
}

function topIn(page: DOMRect, element: Element): number {
  return element.getBoundingClientRect().top - page.top;
}

function measure(page: Element, message: Element | null): Before {
  const rect = page.getBoundingClientRect();
  return {
    hadMessage: message !== null,
    page: rect,
    blocks: new Map(
      [...page.children].map((block) => [block, topIn(rect, block)]),
    ),
    cards: placesOf(page),
  };
}

function showMessage(element: HTMLElement, {hadMessage}: Before): Movement {
  // Above what slides out from under it, so that its buttons take a click.
  Object.assign(element.style, {position: 'relative', zIndex: '1'});
  return {
    element,
    frames: [{opacity: hadMessage ? 0.4 : 0}, {opacity: 1}],
    timing: {
      duration: durationNormal,
      easing: ease,
      delay: hadMessage ? 0 : messageDelay,
    },
  };
}

/** Slides everything below the message from where it was. */
function makeRoom(page: Element, message: Element, before: Before): Movement[] {
  // With no cards before, the count would slide over what was there.
  if (before.cards.size === 0) {
    return [];
  }
  const rect = page.getBoundingClientRect();
  const blocks = [...page.children];
  return blocks
    .slice(blocks.findIndex((block) => block.contains(message)) + 1)
    .flatMap((element) => {
      const was = before.blocks.get(element);
      const room = was === undefined ? 0 : was - topIn(rect, element);
      if (Math.abs(room) <= 1) {
        return [];
      }
      const frames = [
        {transform: `translateY(${room}px)`},
        {transform: 'none'},
      ];
      const timing = {duration: durationGentle, easing: settle};
      return [{element, frames, timing}];
    });
}

/**
 * Only what is in view moves, and up to a window's height around it, so that a
 * long gallery stays quick. The page itself also shifts, which brings cards in.
 */
function isNearView({top, bottom}: DOMRect): boolean {
  const height = window.innerHeight;
  return bottom > -height && top < 2 * height;
}

function isEverNearView(now: Place, was: Place | undefined): boolean {
  return isNearView(now.rect) || (was !== undefined && isNearView(was.rect));
}

/** Above the cards that fade in, so that a click goes to the card that moves. */
function slide(
  element: Element,
  [x, y]: [number, number],
  delay: number,
): Movement {
  const frames = [
    {transform: `translate(${x}px, ${y}px)`, zIndex: 1},
    {transform: 'none', zIndex: 1},
  ];
  const timing = {duration: durationSlow, easing: settle, delay};
  return {element, frames, timing};
}

function comeBack(element: Element): Movement {
  const frames = [
    {...unseen, transform: small},
    {...seen, transform: 'none'},
  ];
  const timing = {
    duration: durationGentle,
    easing: settle,
    delay: returnDelay,
  };
  return {element, frames, timing};
}

function moveCard(
  [element, now]: [Element, Place],
  was: Place | undefined,
  {delay, isBack}: {delay: number; isBack: boolean},
): Movement[] {
  // The page may yet scroll to the card that comes back.
  if (!isBack && !isEverNearView(now, was)) {
    return [];
  }
  if (!was) {
    return [comeBack(element)];
  }
  const [x, y] = [was.x - now.x, was.y - now.y];
  // A card that changes row and column would cross others, so it fades in.
  if (Math.abs(x) > 1 && Math.abs(y) > was.rect.height / 2) {
    const timing = {duration: durationGentle, easing: ease, delay};
    return [{element, frames: [unseen, seen], timing}];
  }
  return Math.hypot(x, y) <= 1 ? [] : [slide(element, [x, y], delay)];
}

/** The card of the template that "Undo" or "Restore" has brought back. */
function cardThatIsBack(result: Result): Element | null | undefined {
  return result.message?.card === undefined
    ? null
    : document.getElementById(cardLinkId(result.message.card))?.closest('li');
}

/**
 * A copy of a card that has left, where it was. It can't be clicked, focused or
 * read out.
 */
function pictureOf(
  item: Element,
  {rect}: Place,
  page: DOMRect,
): HTMLElement | undefined {
  const picture = item.firstElementChild?.cloneNode(true);
  if (!(picture instanceof HTMLElement)) {
    return undefined;
  }
  picture.setAttribute('inert', '');
  picture.setAttribute('aria-hidden', 'true');
  picture.removeAttribute('data-marked');
  picture.querySelectorAll('[id]').forEach((part) => {
    part.removeAttribute('id');
  });
  Object.assign(picture.style, {
    position: 'absolute',
    margin: '0',
    pointerEvents: 'none',
    left: `${rect.left - page.left}px`,
    top: `${rect.top - page.top}px`,
    width: `${rect.width}px`,
    height: `${rect.height}px`,
  });
  return picture;
}

interface CardMovementProps {
  /** The message that comes with a card leaving or coming back. */
  result: Result;
  /** What holds the message, the cards and everything around them. */
  pageRef: RefObject<HTMLElement | null>;
  messageRef: RefObject<HTMLElement | null>;
}

// eslint-disable-next-line @eslint-react/no-class-component -- Only a class can read the page just before React changes it.
export class CardMovement extends Component<CardMovementProps> {
  /** Ends what the last change started. */
  private readonly stops: (() => void)[] = [];

  override componentWillUnmount(): void {
    this.stops.splice(0).forEach((stop) => stop());
  }

  override getSnapshotBeforeUpdate({result}: CardMovementProps): Before | null {
    const {result: next, pageRef, messageRef} = this.props;
    const moves =
      tellsOfMove(next, result) &&
      !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    return moves && pageRef.current
      ? measure(pageRef.current, messageRef.current)
      : null;
  }

  override componentDidUpdate(
    _props: CardMovementProps,
    _state: unknown,
    before: Before | null,
  ): void {
    const page = this.props.pageRef.current;
    const message = this.props.messageRef.current;
    if (!before || !page || !message) {
      return;
    }
    // Ends the last movement first, so that what is measured is at rest.
    this.stops.splice(0).forEach((stop) => stop());
    const cards = [...placesOf(page)];
    const gone = [...before.cards].filter(([card]) => !card.isConnected);
    const delay = gone.length > 0 ? cardDelay : 0;
    const back = cardThatIsBack(this.props.result);
    const movements = [
      showMessage(message, before),
      ...makeRoom(page, message, before),
      ...cards.flatMap((card) =>
        moveCard(card, before.cards.get(card[0]), {
          delay,
          isBack: card[0] === back,
        }),
      ),
    ];
    for (const movement of movements) {
      this.play(movement);
    }
    for (const [card, place] of gone) {
      if (isNearView(place.rect)) {
        this.fadeOut(page, pictureOf(card, place, before.page));
      }
    }
  }

  // eslint-disable-next-line @typescript-eslint/class-methods-use-this -- React asks every class for it.
  override render(): null {
    return null;
  }

  private play({element, frames, timing}: Movement): Animation {
    const animation = element.animate(frames, {...timing, fill: 'backwards'});
    this.stops.push(() => animation.cancel());
    return animation;
  }

  private fadeOut(page: Element, element: HTMLElement | undefined): void {
    if (!element) {
      return;
    }
    // First, so that the cards paint over it.
    page.prepend(element);
    const frames = [
      {opacity: 1, transform: 'none'},
      {opacity: 0, transform: small},
    ];
    const timing = {duration: durationFast, easing: ease};
    this.play({element, frames, timing}).onfinish = () => element.remove();
    this.stops.push(() => element.remove());
  }
}
