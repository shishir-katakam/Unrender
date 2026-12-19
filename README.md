# Unrender 0.3.0

## Audio lab

Open audio-demo/index.html for a local five-track demonstration. Try Preview mix then press Play. Mute, adjust volume or listen to one WAV alone. The first mix is based on two synthetic voices with manually specified turn boundaries. Listen before using any result.

Create a project with unrender.py first. From this folder:

```sh
python sound.py recovered/project.json --separate
python sound.py recovered/project.json --speaker-b turns.json
python sound.py recovered/project.json --replace music.wav new-song.wav
python sound.py recovered/project.json --replace effects.wav impact.wav --reference dry.wav processed.wav
python sound.py recovered/Unrender.json --output mastered.wav
python render.py recovered/Unrender.json -o rebuilt.mp4
```

These are independent examples. The first four regenerate project.json and index.html and can overwrite previously generated stems, so back up edits first. Use the browser's JSON export, saved in the media folder, to pass the new mixer settings to the final two commands. WAV and MP4 rendering apply levels and scale back peaks above full scale. XML and MLT currently export unity-gain tracks. Browser preview can drift or clip and needs local audio playback permissions. Short replacements are padded with silence, long ones are trimmed at render. All tracks start at zero.

**Limitations.** This experimental CPU algorithm estimates central speech, stationary background noise, transients and remaining music. Its stereo and spectral assumptions break on many mixes. Speaker A/B are pitch groups, not verified identities. For accurate timing supply a JSON file such as [[2.1,3.6],[5,7.8]] for speaker B, with A taking the remainder. Simultaneous speakers can bleed together. The optional effect transfer estimates up to six delayed copies of the signal from aligned dry and processed reference files. It does not recover arbitrary plugins, compression or long reverbs. It rejects poor matches. Use short clips, as processing holds audio in memory.


Recover a cut list from an exported video. Give it your camera rolls to find the source frames, review possible matches and export a fresh timeline.

**Try the included reel** — unzip the entire release and open [sample/index.html](sample/index.html) in a desktop browser with H.264 playback. Click a shot, check the candidate below the list and choose **Use camera shot**. The player always shows the finished reference. Export MLT beside the media or try the prebuilt [example timeline](sample/edit.mlt). The demo is a synthetic nine-second motion study. Its camera files are deliberately shuffled. Toggle all three to remove the caption by switching to footage recorded before it was added.

## New in 0.2

Open showcase/index.html to try a dissolve and mirrored color grade. Select each candidate and click Use reconstruction. For a preselected render run python render.py showcase/linked.json -o comparison.mp4. The browser source panel plays the candidate, while the large viewer remains the reference.

Transition analysis searches for quiet boundaries and sustained changes that fit a linear dissolve, directional wipe, or fade to/from black. It preserves transition frames from the export by default. A dissolve or wipe with matching source footage on both sides and adequate handles gets a second, independently reconstructed clip. Fades to black are labeled and preserved. Complex motion, overlapping effects, wipes with soft edges and very slow fades may be missed. Each transition is exported as footage rather than a native transition object.

If normal matching fails or has a large error, a second pass tests mirroring and a global RGB gain and offset. These estimates are stored in JSON and rendered into optional replacement clips. Original plugin settings, masks, LUTs and keyframe curves cannot be uniquely recovered. Normalized matching can be costly for large rolls. Automatic merging of consecutive, contiguous source matches suppresses false cuts but can hide intentional edit points.

Use --webm for browsers lacking H.264 support. This creates additional VP9 review files with FFmpeg (libvpx and libopus required). The included samples already have these. Only English OCR is exercised in the sample.

## Editor compatibility test

Run python native_test.py to create sample/native.xml with the correct local paths. Import into an empty 24 fps project in Premiere Pro or Resolve, using legacy Final Cut Pro XML. Confirm three 72-frame clips in roll order 3, 1, 2, starting at source frames 12, 36, 24. Check the 9-second audio and media links. If available run premiere_check.jsx in an ExtendScript-capable Premiere host or python resolve_check.py with the Resolve scripting module configured and the imported timeline active. These scripts read the current timeline. Export the imported timeline back to legacy XML and run python native_test.py path/to/roundtrip.xml for a strict comparison. A renamed media file or changed track structure may require manual review. No native editor pass is claimed.

## Run locally

Use Python 3.10+, NumPy and FFmpeg with ffprobe, libx264 and AAC on PATH. Optional Tesseract with the relevant language data reads lower-third text. Run commands from the extracted folder. On Windows use py instead of python if needed.

```sh
python -m pip install -r requirements.txt
python unrender.py
```

The desktop picker uses Tkinter. Choose the final video, select camera files or cancel the second dialog to skip them, and name a new folder. Keep the terminal open during analysis. For headless use or custom settings:

```sh
python unrender.py final.mp4 -o recovered
python unrender.py final.mp4 --raw A.mov B.mp4 --ocr eng --threshold 32 -o recovered2
```

Open the resulting index.html. Lower the threshold for more cuts. The default is a 32-level average RGB change on a 0–255 scale. Split at the player position or join adjacent shots. Joining resets both pieces to the master. Undo applies to shot edits. Edit caption times in seconds. Changes live in the tab until exported.

## Save and render

1. Save the **Project JSON** download next to master.mp4 as Unrender.json. To reload it, run the first command below. It replaces the generated index.html and project.json. Keep copies of prior versions.
2. Render a new MP4 with the second command. This uses the original mix, fits linked clips inside the frame and leaves subtitle cues separate. It requires temporary storage for intermediate clips.
3. For Shotcut save **MLT** in the same folder as master.mp4. FCP 7 XML contains absolute media paths. After moving the folder or trying the packaged demo, reopen with the first command before exporting XML. Relink media in the editor if needed. Import SRT separately. Captions baked into the export remain visible unless you substitute clean footage.

```sh
python render.py recovered/Unrender.json --reopen
python render.py recovered/Unrender.json -o rebuilt.mp4
```

Optional experimental audio: install Demucs separately in a compatible environment and add --stems. The first run downloads model weights. Two estimated tracks replace the mix in the timeline exports. Vocals can include singing, and accompaniment can include effects and speech. This is not three-way dialogue, music and effects isolation. No hosted AI service or API key is required.

## How recovery works

FFmpeg produces silent full-resolution H.264 working copies at a common integer frame rate and a stereo 48 kHz WAV mix when available. The source files are untouched. For each detected hard cut, Unrender compares seven sampled 16×10 RGB frames against every possible starting frame in each roll. It checks up to 41 frames for the strongest candidates. Pixel error is mean absolute channel error. Near ties or errors above 7 require review. Scores above 22 are discarded. A low error is evidence of visual similarity, never proof of the original edit.

Start with short SDR clips at normal speed. The scan scales with shots × total camera frames. Fingerprints consume about 52 MB per hour at 30 fps per stream, with additional transient buffers and disk usage. Working copies are re-encoded, capped at 60 fps and rounded to integer fps. Variable frame rates, HDR, color shifts, letterboxing, speed changes, repeated scenes, heavy crops, quick flashes and dissolves can lead to wrong or missing matches. Review automatically linked shots too. No original effects, hidden pixels, handles outside the available media, or native editor project metadata can be inferred reliably. OCR samples twice per second and may see unrelated text. Use trusted local media and projects.

## Verification

Run python verify.py with Node.js 20+, NumPy and FFmpeg with drawtext and an installed font. Tesseract English and melt enable additional checks. The script generates footage, invokes the actual review script using a minimal DOM stand-in, verifies XML, tests MLT rendering when available and decodes the rebuilt MP4. For optional visual testing install Playwright and Chromium and run python browser_test.py. The supplied smoke.html is a test fragment to append to a temporary copy of sample/index.html, beside its media. Check the document title for PASS after playback. Run python benchmark.py with scikit-learn installed and the Inkscape tutorial GIF directory as its argument to reproduce the screen recording and photographic experiments. See TESTS.txt for the measured scope.

Run python audio_test.py to reproduce the controlled audio check with an FFmpeg build containing flite.
