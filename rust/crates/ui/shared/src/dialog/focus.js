/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:41:41.125792
+ Revised: 	2026/12/27 23:47:03.910599
*/

// Where the keyboard is while a dialog is open (`dialog.rs`). It watches the page instead of being told by each dialog:
// what is drawn and what is asked of the page reach it by different ways, in no fixed order. Android's oldest WebView
// here is Chrome 83.

const STOPS = 'a[href], button, input, select, textarea, [tabindex]';
// the open dialogs, the last opened at the end, and what had the focus before each
let open = [];

// a screen under the open one keeps its place, and is only made invisible
const isSeen = (element) => element.getClientRects().length > 0 && getComputedStyle(element).visibility === 'visible';

// the last opened on the open screen; the others wait on theirs
const newest = () => {
    const seen = open.filter(({ box }) => isSeen(box));
    return seen.length ? seen[seen.length - 1].box : null;
};

const focused = () => {
    const now = document.activeElement;
    return now && now !== document.body ? now : null;
};

const take = (element) => element.focus({ preventScroll: true });

const added = (changes) => {
    const boxes = [];
    for (const { addedNodes } of changes) {
        for (const node of addedNodes) {
            if (node.nodeType !== Node.ELEMENT_NODE) continue;
            if (node.matches('.dialog')) boxes.push(node);
            boxes.push(...node.querySelectorAll('.dialog'));
        }
    }
    const isNew = (box, at) => box.isConnected && boxes.indexOf(box) === at && !open.some((one) => one.box === box);
    return boxes.filter(isNew);
};

const look = (changes) => {
    const boxes = added(changes);
    const closed = open.filter(({ box }) => !box.isConnected);
    if (!boxes.length && !closed.length) return;
    open = open.filter(({ box }) => box.isConnected);
    // a dialog that takes the place of another also gives the focus back to what opened that one
    const before = [focused(), ...closed.reverse().map(({ from }) => from)].find((one) => one && one.isConnected) || null;
    for (const box of boxes) {
        const from = before && !box.contains(before) ? before : null;
        open.push({ box, from });
    }
    const top = newest();
    if (boxes.length) {
        // not a field: on a phone that would open the keyboard. One that asks for the focus takes it from here
        if (top && !top.contains(focused())) take(top);
    } else if (!focused()) {
        const back = before && (!top || top.contains(before)) ? before : top;
        if (back) take(back);
    }
};

const keepInside = (event) => {
    if (event.key !== 'Tab') return;
    const box = newest();
    if (!box) return;
    const stops = [...box.querySelectorAll(STOPS)].filter((stop) => !stop.disabled && stop.tabIndex >= 0 && isSeen(stop));
    const now = focused();
    const isInside = box.contains(now);
    const edge = event.shiftKey ? stops[0] : stops[stops.length - 1];
    if (isInside && now !== edge && !(now === box && (event.shiftKey || !stops.length))) return;
    event.preventDefault();
    take((event.shiftKey ? stops[stops.length - 1] : stops[0]) || box);
};

new MutationObserver(look).observe(document.body, { childList: true, subtree: true });
document.addEventListener('keydown', keepInside);
