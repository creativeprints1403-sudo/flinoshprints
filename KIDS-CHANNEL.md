# Bolt & Momo kids' channel

A separate YouTube channel for the Bolt & Momo cartoons, made and uploaded for free by
`.github/workflows/kids-channel.yml` (twice a day, 10:00 and 18:00 IST).

- **Episodes** live in `scripts/kids-episodes.json` and are posted top to bottom. To add more, copy an
  episode, give it a new `id`, and put it at the end. `scene` can be park, farm, space, ocean or night.
  A beat with `"countdown": 3` in its `prop` shows a 3-second "can you guess?" timer.
- **Voices** are Kokoro (free, Apache 2.0): Bolt is `am_michael`, Momo is `af_sky`, both lifted a little in pitch.
- **Uploads** go to the channel whose token is in the `KIDS_YT_REFRESH_TOKEN` secret (same OAuth client as
  the main uploads). Every video is marked made for kids; descriptions have no links.
  `social/kids-posted.json` records what's up. `KIDS_PER_DAY` caps uploads (default 2).
- **Watch before posting:** Actions, "Kids channel (Bolt & Momo)", Run workflow, tick "Only make videos",
  then download `kids-videos` from the run page.
