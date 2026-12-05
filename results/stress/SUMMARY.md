# Breaking-point stress sweep

20 HTML versions, Chromium 159.0.8154.6, measured serially in 540.8 s.
Cells show first failing tested level and yield (unbroken levels / all levels).
— means no failure was observed. Baseline layout failures alone do not count as breaks.

| Design | Name length · phone | Name length · desktop | Amount digits · phone | Amount digits · desktop | Deal count · phone | Deal count · desktop | Width |
|---|---:|---:|---:|---:|---:|---:|---:|
| [robust r0](pipeline_robust__r0.json) | — · 10/10 | — · 10/10 | — · 13/13 | — · 13/13 | — · 9/9 | — · 9/9 | — · 9/9 |
| [fragile r0](pipeline_fragile__r0.json) | 40 · 3/10 | 40 · 3/10 | 3 · 6/13 | 3 · 6/13 | 10 · 4/9 | 10 · 4/9 | 1024 · 1/9 |
| [amazon_ergo-1.0__tickets__run1 r0](pipeline_amazon_ergo-1.0__tickets__run1__r0.json) | — · 10/10 | — · 10/10 | — · 13/13 | — · 13/13 | — · 9/9 | — · 9/9 | — · 9/9 |
| [amazon_ergo-1.0__tickets__run1 r1](pipeline_amazon_ergo-1.0__tickets__run1__r1.json) | — · 10/10 | — · 10/10 | — · 13/13 | — · 13/13 | — · 9/9 | — · 9/9 | — · 9/9 |
| [amazon_ergo-1.0__tickets__run2 r0](pipeline_amazon_ergo-1.0__tickets__run2__r0.json) | — · 10/10 | — · 10/10 | — · 13/13 | — · 13/13 | — · 9/9 | — · 9/9 | — · 9/9 |
| [amazon_ergo-1.0__tickets__run2 r1](pipeline_amazon_ergo-1.0__tickets__run2__r1.json) | — · 10/10 | — · 10/10 | — · 13/13 | — · 13/13 | — · 9/9 | — · 9/9 | — · 9/9 |
| [meta_muse-spark-open__tickets__run1 r0](pipeline_meta_muse-spark-open__tickets__run1__r0.json) | — · 10/10 | — · 10/10 | — · 13/13 | — · 13/13 | — · 9/9 | — · 9/9 | 768 · 8/9 |
| [meta_muse-spark-open__tickets__run1 r1](pipeline_meta_muse-spark-open__tickets__run1__r1.json) | — · 10/10 | — · 10/10 | — · 13/13 | — · 13/13 | — · 9/9 | — · 9/9 | — · 9/9 |
| [meta_muse-spark-open__tickets__run2 r0](pipeline_meta_muse-spark-open__tickets__run2__r0.json) | — · 10/10 | — · 10/10 | — · 13/13 | — · 13/13 | — · 9/9 | — · 9/9 | 768 · 8/9 |
| [meta_muse-spark-open__tickets__run2 r1](pipeline_meta_muse-spark-open__tickets__run2__r1.json) | — · 10/10 | — · 10/10 | — · 13/13 | — · 13/13 | — · 9/9 | — · 9/9 | — · 9/9 |
| [openai_gpt-5.2__tickets__run1 r0](pipeline_openai_gpt-5.2__tickets__run1__r0.json) | — · 10/10 | — · 10/10 | — · 13/13 | — · 13/13 | 50 · 8/9 | 50 · 8/9 | 900 · 2/9 |
| [openai_gpt-5.2__tickets__run1 r2](pipeline_openai_gpt-5.2__tickets__run1__r2.json) | — · 10/10 | — · 10/10 | — · 13/13 | 13 · 10/13 | 50 · 8/9 | 50 · 8/9 | 900 · 2/9 |
| [openai_gpt-5.2__tickets__run2 r0](pipeline_openai_gpt-5.2__tickets__run2__r0.json) | — · 10/10 | 30 · 2/10 | — · 13/13 | 6 · 3/13 | — · 9/9 | — · 9/9 | — · 9/9 |
| [openai_gpt-5.2__tickets__run2 r2](pipeline_openai_gpt-5.2__tickets__run2__r2.json) | — · 10/10 | 30 · 2/10 | — · 13/13 | 6 · 3/13 | — · 9/9 | — · 9/9 | — · 9/9 |
| [amazon_ergo-1.0 r0](pipeline_amazon_ergo-1.0__r0.json) | 10 · 0/10 | 10 · 0/10 | 3 · 0/13 | 3 · 0/13 | 1 · 0/9 | 1 · 0/9 | 1280 · 0/9 |
| [amazon_ergo-1.0 r2](pipeline_amazon_ergo-1.0__r2.json) | — · 10/10 | — · 10/10 | — · 13/13 | — · 13/13 | — · 9/9 | — · 9/9 | — · 9/9 |
| [meta_muse-spark-open r0](pipeline_meta_muse-spark-open__r0.json) | 80 · 5/10 | 80 · 5/10 | — · 13/13 | — · 13/13 | — · 9/9 | — · 9/9 | — · 9/9 |
| [meta_muse-spark-open r2](pipeline_meta_muse-spark-open__r2.json) | — · 10/10 | — · 10/10 | — · 13/13 | — · 13/13 | — · 9/9 | — · 9/9 | — · 9/9 |
| [openai_gpt-5.2 r0](pipeline_openai_gpt-5.2__r0.json) | — · 10/10 | — · 10/10 | — · 13/13 | — · 13/13 | — · 9/9 | — · 9/9 | — · 9/9 |
| [openai_gpt-5.2 r3](pipeline_openai_gpt-5.2__r3.json) | — · 10/10 | — · 10/10 | — · 13/13 | — · 13/13 | 5 · 4/9 | — · 9/9 | 768 · 3/9 |

See [yield.json](yield.json) for the fraction of versions unbroken at each load.
