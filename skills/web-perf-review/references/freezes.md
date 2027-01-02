# Freezes when used

A freeze is one piece of work on the main thread that nothing can interrupt. Over 50 ms is a
[long task](https://web.dev/articles/optimize-long-tasks). Nothing responds or redraws until it ends.

## Split the slow tap

[Three parts](https://web.dev/articles/optimize-inp), as the script shows them:

| Largest part | Look for |
| --- | --- |
| Wait to start | Other work was running: start-up script, a timer, a third party, the tap before this one |
| Running handlers | Work in the handler, or a state change that redraws too much |
| Drawing | Style and layout of too many elements, a big canvas, work in `requestAnimationFrame` |

Slow because of a network reply? That is not a freeze. Show that something is happening at once, then look at the server.

## Fixes, cheapest first

1. **Do less.** Most freezes are the same work repeated: a date formatter made per row, a sort per key, a search through a list
   inside a loop. Make it once, outside the loop.
2. **Do it later.** Draw the answer first, then the rest:

   ```js
   updateBox(event);
   requestAnimationFrame(() => setTimeout(() => { countWords(); save(); }));
   ```

3. **Cut it up**, when the work is long and has to happen now. `scheduler.yield()` isn't
   [in every browser](https://web.dev/articles/optimize-long-tasks), so keep a fallback:

   ```js
   const pause = () => globalThis.scheduler?.yield?.() ?? new Promise((done) => setTimeout(done));
   let last = performance.now();
   for (const item of items) {
     handle(item);
     if (performance.now() - last > 50) { await pause(); last = performance.now(); }
   }
   ```

   `forEach` doesn't wait. And the user can act between pieces, so the data may change halfway: check for a newer run
   and stop the old one.
4. **Move it to a worker**: parsing, search, maths. Not for work on the page itself. Sending large data has a cost of its own.

Cutting up makes the total longer. Don't use `isInputPending()`:
[its makers no longer advise it](https://web.dev/articles/optimize-long-tasks).

## Forced layout

Changing the page and then asking for a size makes the browser lay out [at once](https://web.dev/articles/avoid-large-complex-layouts-and-layout-thrashing).
In a loop, it does so every time round. The script prints "layout forced by script" with the line that asked.

```js
for (const row of rows) row.style.width = box.offsetWidth + 'px';   // lays out once per row

const width = box.offsetWidth;                                       // once
for (const row of rows) row.style.width = width + 'px';
```

- What asks: `offsetWidth`/`offsetHeight`, `getBoundingClientRect()`, `getComputedStyle()` values, `scrollTop`, `scrollIntoView()`, `focus()`.
- One ask is enough if the page is big: a measure in `useLayoutEffect` after a large draw lays out the whole page inside the task.
  Ask only when the answer is needed. `ResizeObserver` gives sizes after layout, for free.
- A read with no change before it is cheap, and not a finding.

## Long lists and large pages

Style and layout grow with the number of elements. Lighthouse warns from
[800 and fails at 1,400](https://web.dev/articles/dom-size-and-interactivity). That is a lead: if the trace shows little
style and layout, leave it.

| Option | Good for | Cost |
| --- | --- | --- |
| Show fewer: pages, "show more" | Most lists | One more tap |
| [`content-visibility: auto`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/content-visibility) with `contain-intrinsic-size: auto 80px` | Long pages and feeds. Find-in-page, Tab and screen readers keep working | The elements and their script cost stay. Wrong sizes make the scrollbar jump. It clips what sticks out, such as menus. Newer browsers only; others ignore it |
| [Virtual rows](https://web.dev/articles/virtualize-long-lists-react-window) | Thousands of rows, or costly rows | Find-in-page and screen readers miss rows that aren't there. Scroll position, focus and row heights become your job |

Is the time in script, not in layout? Then `content-visibility` won't help: the rows are still made. Measuring an element
inside a skipped part brings the work back.

## React: work repeated on each render

A state change redraws that component and [everything below it](https://react.dev/learn/react-compiler/introduction).
That is normally fine. It is a finding only when the trace shows the time.

1. **Is React Compiler on?** Look in the build config for `babel-plugin-react-compiler` or `reactCompiler`. Then adding `memo` by hand is
   [not normally needed](https://react.dev/reference/react/memo).
2. **Move the state down** to the part that uses it, or pass the slow part as `children`. Often no `memo` is needed.
3. **An Effect that sets state** [draws again](https://react.dev/learn/you-might-not-need-an-effect), and may start a chain. Work the value out while rendering.
4. **`memo` and `useMemo`**, only when renders are slow, frequent and have the same props. One prop that is new each time
   (`style={{}}`, `onClick={() => …}`, a context value built inline) [breaks it](https://react.dev/reference/react/memo).
   React's own rule of thumb: a calculation under [about 1 ms](https://react.dev/reference/react/useMemo) isn't worth it.
5. **Typing into a filter**: keep the box quick with [`useDeferredValue`](https://react.dev/reference/react/useDeferredValue) for
   the slow list. It helps only if the list is wrapped in `memo`.
6. Random or index `key`s on a list that changes order build rows again, and can lose what the user typed.

To see which component: a [`<Profiler>`](https://react.dev/reference/react/Profiler) around the suspect, in the copy, with a profiling build. Compare
`actualDuration` with `baseDuration`: equal on an update means nothing was skipped.

## Memory that grows

Slower the longer the page is open? Repeat one action, such as open and close a dialog, 5 and then 20 times. Force a clean-up
each time (DevTools, Performance, tick Memory, the broom) and compare the heap and the number of elements. Growing each
time is a [leak](https://developer.chrome.com/docs/devtools/memory-problems). One step up and then flat is a cache.

- Usual causes: listeners, timers, observers and subscriptions with no clean-up; a `Map` that only grows; removed elements still
  held by a variable; object URLs never revoked.
- To find the holder: two heap snapshots, then filter by `Detached`.
- The script doesn't measure this. Without a growing number, report a missing clean-up as a lead, not as a leak.

A component that mounts once for the life of the page needs no clean-up for memory's sake.
