# Build log

Real problems, in the order they happened. Times were taken on a 4-core i5-6200U
laptop that was busy with other builds, so treat them as rough.

## 1. One misspelled search took most of a second

- **Symptom:** "generater expresions" took a median of 796 ms over nine runs. The
  correctly spelled version took 30 ms.
- **Cause:** each unknown word ran the full edit distance against every one of the
  8,555 indexed words whose length was close enough.
- **Fix:** each word gets a 64-bit mask with one bit per letter used. One typo can
  change at most two bits, so words with more differing bits are skipped without
  measuring them. The median fell to 116 ms in the same benchmark, and the
  relevance score did not change. A property test checks that the shortcut never
  drops a word that is really within the limit.

## 2. I left that shortcut out of the browser port

- **Symptom:** the ranking tests passed, but in a real browser the same misspelled
  search blocked the page for 100 to 190 ms.
- **Cause:** I had assumed JavaScript was fast enough without it, and wrote a
  comment saying so. I hadn't measured it.
- **Fix:** I ported the mask too, with 32 bits because that is what JavaScript's
  bit operators use. Four later runs showed 23 to 30 ms. The 266 comparison
  queries still match Python.

## 3. A browser check ended with "Target crashed"

- **Symptom:** one automated run lost its Chrome tab halfway.
- **Cause:** not proven. The machine had 0.8 GB of memory free. The same check then
  passed three times in a row without code changes, so I suspect memory, not the page.
- **Fix:** none made.
