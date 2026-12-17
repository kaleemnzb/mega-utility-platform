# GyanGem Education

Every programme uses the same static day-wise v2.0 model. DyEO has 70 study days and only Day 1 is published. Telangana Studies, Hindi Sahitya and Computer Science remain planned. Telangana History, Movement and Geography can appear as ordinary headings in the same daily sequence.

## Adding a programme

1. Copy a planned programme directory’s config.json. Set a unique id, displayName, language, description, SEO defaults, HTTPS baseUrl and contentDirectory. Keep the existing day route pattern and reuse the seven study sections as appropriate.
2. Set navigation.dayCount when the schedule is known. Keep publishedDays empty during planning.
3. Prepare content/day-NN.json using the existing [v2.0 day structure](dyeo/content/day-01.json). Preserve source order, block IDs and references. Review the source before marking it source-complete.
4. Only after publication approval, set the programme to active and list reviewed day numbers in navigation.publishedDays. Use the shared command below with the appropriate paths.

## Rendering locally

From the repository root, render a separate copy of the existing Day 1 page with Python 3.10+.

```sh
python education/shared/python/render_day.py --config education/dyeo/config.json --data education/dyeo/content/day-01.json --out /tmp/gyangem-day-01.html
```

Always specify --out for previews. Without it, the shared command writes day-NN/index.html beside the programme config. The original DyEO script remains available.

See the [architecture](_internal/ARCHITECTURE.md) and [regression checks](shared/tests/README.md).
