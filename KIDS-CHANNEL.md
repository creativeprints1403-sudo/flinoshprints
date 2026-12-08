# Bolt & Momo kids' channel

A separate YouTube channel for the Bolt & Momo cartoons, made and uploaded for free by
`.github/workflows/kids-channel.yml` (three a day at 10:00, 14:00 and 18:00 IST, plus long compilations every Sunday).

- **Episodes** live in `scripts/kids-episodes.json` and are posted top to bottom. To add more, copy an
  episode, give it a new `id`, and put it at the end. `scene` can be park, farm, space, ocean or night.
  A beat with `"countdown": 3` in its `prop` shows a 3-second "can you guess?" timer.
- **Voices** are Kokoro (free, Apache 2.0): Bolt is `am_michael`, Momo is `af_sky`, both lifted a little in pitch.
- **Uploads** go to the channel whose token is in the `KIDS_YT_REFRESH_TOKEN` secret (same OAuth client as
  the main uploads). Every video is marked made for kids; descriptions have no links.
  `social/kids-posted.json` records what's up. `KIDS_PER_DAY` caps uploads (default 2).
- **Watch before posting:** Actions, "Kids channel (Bolt & Momo)", Run workflow, tick "Only make videos",
  then download `kids-videos` from the run page.
- **Hindi:** episodes with `"lang": "hi"` use the free Kokoro v1.0 Hindi voices (Bolt `hm_omega`, Momo `hf_beta`)
  and the Baloo 2 font (OFL). Each Hindi episode sits right after its English one, so the channel alternates.
- **Weekly compilations:** every Sunday the latest 6 to 10 uploaded episodes of each language are joined into one
  landscape long video (more earnings per view and counts towards watch hours). Run it any time with the
  "compilation" tick box.
- **Quota:** YouTube allows about 6 uploads a day per Google Cloud project, shared with the Hours Saved
  uploads. If uploads fail with a quota error, lower `KIDS_PER_DAY`.
