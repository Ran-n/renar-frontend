/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 01:51:34.004541
+ Revised: 	2026/12/28 07:30:19.445767
*/

// Put into the app's page before the first press: no link may open the person's browser, and no copy may take the place
// of what is on their clipboard. Both are written down instead.
window.leftFor ??= [];
window.copied ??= [];
if (!window.isWatched) {
    window.isWatched = true;
    window.addEventListener('click', (event) => {
        const link = event.target instanceof Element && event.target.closest('a[href]');
        if (!link) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        window.leftFor.push(link.href);
    }, true);
    Object.defineProperty(navigator, 'clipboard', {
        value: { writeText: async (text) => { window.copied.push(text); } },
    });
    // Until nothing on the page has changed for a moment, or for long enough: some pages never rest.
    window.atRest = () => new Promise((resolve) => {
        const end = setTimeout(done, 1500);
        let still = setTimeout(done, 100);
        const changes = new MutationObserver(() => {
            clearTimeout(still);
            still = setTimeout(done, 100);
        });
        changes.observe(document.body, { subtree: true, childList: true, attributes: true, characterData: true });
        function done() {
            clearTimeout(end);
            clearTimeout(still);
            changes.disconnect();
            resolve();
        }
    });
}
// How wide and how high a finger may miss the middle of each `selector` that shows and still press it, in pixels.
window.reachOf = (selector) => {
    const FAR = 40;
    return [...document.querySelectorAll(selector)].filter((one) => one.checkVisibility({ visibilityProperty: true })).map((one) => {
        one.scrollIntoView({ block: 'center', inline: 'center' });
        const { left, top, width, height } = one.getBoundingClientRect();
        const middle = [left + width / 2, top + height / 2];
        const isOn = (x, y) => document.elementFromPoint(x, y)?.closest('button') === one;
        const to = (x, y) => {
            let far = 0;
            while (far < FAR && isOn(middle[0] + x * (far + 1), middle[1] + y * (far + 1))) far += 1;
            return far;
        };
        const named = one.getAttribute('aria-label') || one.innerText;
        return { named, width: to(-1, 0) + 1 + to(1, 0), height: to(0, -1) + 1 + to(0, 1) };
    });
};
