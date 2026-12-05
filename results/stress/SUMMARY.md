# Breaking-point stress sweep

| Design | Model | Run | Round | Name length · phone | Name length · desktop | Amount digits · phone | Amount digits · desktop | Deal count · phone | Deal count · desktop | Width · any |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| pipeline_robust | robust | reference | 0 | 300 | 300 | 15 | 15 | 5000 | 5000 | 1280 |
| pipeline_fragile | fragile | reference | 0 | 30 | 30 | — | — | — | — | 1280 |
| pipeline_amazon_ergo-1.0__tickets__run1 | amazon/ergo-1.0 | run1 | 0 | 300 | 300 | 15 | 15 | 5000 | 5000 | 1280 |
| pipeline_amazon_ergo-1.0__tickets__run1 | amazon/ergo-1.0 | run1 | 1 | 300 | 300 | 15 | 15 | 5000 | 5000 | 1280 |
| pipeline_amazon_ergo-1.0__tickets__run2 | amazon/ergo-1.0 | run2 | 0 | 300 | 300 | 15 | 15 | 5000 | 5000 | 1280 |
| pipeline_amazon_ergo-1.0__tickets__run2 | amazon/ergo-1.0 | run2 | 1 | 300 | 300 | 15 | 15 | 5000 | 5000 | 1280 |
| pipeline_meta_muse-spark-open__tickets__run1 | meta/muse-spark-open | run1 | 0 | 300 | 300 | 15 | 15 | 5000 | 5000 | 900 |
| pipeline_meta_muse-spark-open__tickets__run1 | meta/muse-spark-open | run1 | 1 | 300 | 300 | 15 | 15 | 5000 | 5000 | 1280 |
| pipeline_meta_muse-spark-open__tickets__run2 | meta/muse-spark-open | run2 | 0 | 300 | 300 | 15 | 15 | 5000 | 5000 | 900 |
| pipeline_meta_muse-spark-open__tickets__run2 | meta/muse-spark-open | run2 | 1 | 300 | 300 | 15 | 15 | 5000 | 5000 | 1280 |
| pipeline_openai_gpt-5.2__tickets__run1 | openai/gpt-5.2 | run1 | 0 | 300 | 300 | 15 | 15 | 10 | 10 | 900 |
| pipeline_openai_gpt-5.2__tickets__run1 | openai/gpt-5.2 | run1 | 2 | 300 | 300 | 15 | 12 | 10 | 10 | 1280 |
| pipeline_openai_gpt-5.2__tickets__run2 | openai/gpt-5.2 | run2 | 0 | 300 | 20 | 15 | 5 | 5000 | 5000 | 1280 |
| pipeline_openai_gpt-5.2__tickets__run2 | openai/gpt-5.2 | run2 | 2 | 300 | 20 | 15 | 5 | 5000 | 5000 | 1280 |
| pipeline_amazon_ergo-1.0 | amazon/ergo-1.0 | pilot | 0 | — | — | — | — | — | — | — |
| pipeline_amazon_ergo-1.0 | amazon/ergo-1.0 | pilot | 2 | 300 | 300 | 15 | 15 | 5000 | 5000 | 1280 |
| pipeline_meta_muse-spark-open | meta/muse-spark-open | pilot | 0 | 60 | 60 | 15 | 15 | 5000 | 5000 | 1280 |
| pipeline_meta_muse-spark-open | meta/muse-spark-open | pilot | 2 | 300 | 300 | 15 | 15 | 5000 | 5000 | 1280 |
| pipeline_openai_gpt-5.2 | openai/gpt-5.2 | pilot | 0 | 300 | 300 | 15 | 15 | 5000 | 5000 | 1280 |
| pipeline_openai_gpt-5.2 | openai/gpt-5.2 | pilot | 3 | 300 | 300 | 15 | 15 | 5000 | 5000 | 900 |

## Notable curves

- pipeline_fragile round 0 amount_digits/phone breaks at its base level
- pipeline_fragile round 0 amount_digits/phone has a non-monotone break curve
- pipeline_fragile round 0 amount_digits/desktop breaks at its base level
- pipeline_fragile round 0 amount_digits/desktop has a non-monotone break curve
- pipeline_fragile round 0 deal_count/phone breaks at its base level
- pipeline_fragile round 0 deal_count/phone has a non-monotone break curve
- pipeline_fragile round 0 deal_count/desktop breaks at its base level
- pipeline_fragile round 0 deal_count/desktop has a non-monotone break curve
- pipeline_meta_muse-spark-open__tickets__run1 round 0 width/any has a non-monotone break curve
- pipeline_meta_muse-spark-open__tickets__run2 round 0 width/any has a non-monotone break curve
- pipeline_openai_gpt-5.2__tickets__run1 round 0 deal_count/phone has a non-monotone break curve
- pipeline_openai_gpt-5.2__tickets__run1 round 0 deal_count/desktop has a non-monotone break curve
- pipeline_openai_gpt-5.2__tickets__run1 round 2 deal_count/phone has a non-monotone break curve
- pipeline_openai_gpt-5.2__tickets__run1 round 2 deal_count/desktop has a non-monotone break curve
- pipeline_amazon_ergo-1.0 round 0 name_length/phone breaks at its base level
- pipeline_amazon_ergo-1.0 round 0 name_length/desktop breaks at its base level
- pipeline_amazon_ergo-1.0 round 0 amount_digits/phone breaks at its base level
- pipeline_amazon_ergo-1.0 round 0 amount_digits/desktop breaks at its base level
- pipeline_amazon_ergo-1.0 round 0 deal_count/phone breaks at its base level
- pipeline_amazon_ergo-1.0 round 0 deal_count/desktop breaks at its base level
- pipeline_amazon_ergo-1.0 round 0 width/any breaks at its base level
- pipeline_openai_gpt-5.2 round 3 width/any has a non-monotone break curve
