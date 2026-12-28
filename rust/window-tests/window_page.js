/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 01:51:34.004541
+ Revised: 	2026/12/28 04:18:27.961579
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
