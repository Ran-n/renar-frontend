/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 01:51:33.207601
+ Revised: 	2026/12/28 04:18:27.921294
*/

// Finds what can be pressed, or typed in, by the name a person knows it by: its label for screen readers, else its text,
// or for a row its title, which is the first of its texts. Looks in the newest dialog when one is open: nothing under it
// can be reached. Playwright's own way asks for each role by itself, ten times slower.
(() => {
    const PRESSED = 'button, a[href], select, [role=button], [role=tab], [role=switch], [role=radio], [role=checkbox]';
    const TYPED = 'input, textarea, select';
    const isDrawn = (element) => element.checkVisibility({ visibilityProperty: true });
    const plain = (text) => (text ?? '').replace(/\s+/g, ' ').trim();
    const textsOf = (element) => {
        const texts = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
        let first = '';
        while (!first && texts.nextNode()) first = plain(texts.currentNode.data);
        return [plain(element.innerText), first];
    };
    const namesOf = (element) => {
        const label = element.getAttribute('aria-label');
        if (label) return [plain(label)];
        const around = element.matches(TYPED) && element.closest('label');
        return textsOf(around || element);
    };
    const fits = {
        is: (name, wanted) => name === wanted,
        starts: (name, wanted) => name.startsWith(wanted),
        holds: (name, wanted) => name === wanted,
    };
    const queryAll = (root, body) => {
        const { how, name } = JSON.parse(body);
        const reached = [...root.querySelectorAll('.dialog')].filter(isDrawn).at(-1) ?? root;
        return [...reached.querySelectorAll(how === 'holds' ? TYPED : PRESSED)].filter((element) =>
            isDrawn(element) && namesOf(element).some((one) => fits[how](one, name)));
    };
    return { query: (root, body) => queryAll(root, body)[0] ?? null, queryAll };
})()
