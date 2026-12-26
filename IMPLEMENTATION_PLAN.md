# Implementation plan • Intelligent Media Restoration & Semantic Archiving Studio
New standalone Python 3.12 project. No existing application or tests. One local HTTP origin serves the browser and API. Keep user photos on disk, CPU model sessions in memory and vectors in SQLite. No external inference.
1. vision.py + test_studio.py. Decode one to three photos. SIFT ratio matching, RANSAC, geometry gates, feathered warp, masks and explicit reference fallback. Compare Gaussian and nonlocal means denoising on matched crops. Only compute errors for supplied registered clean targets.
2. models.py + fetch.py. Verify pinned weights for relative depth and shared English CLIP encoders. Test soft masks, separate blur output, intensity and top result against unrelated scenes.
3. app.py + static/. Serve a responsive staged browser workflow, validate inputs, retain immutable outputs, export a portable collection and rebuild its index. Test rejection, empty requests, missing assets and restart.
4. data.py. Source licensed camera photographs, preserve attribution, URLs and checksums. Keep evaluation and demo photos separate.
5. setup.cmd, start.cmd. Install dependencies, fetch assets and run python -m pytest -q then python demo.py with Chromium on a separate data root. Capture downloads, logs, screenshots and video. Check peak memory and verify restart.
6. README.md, architecture and test evidence, Vietnamese report (<=10 pages), PDF slides, local video and final_group_ID.zip. Confirm ZIP integrity. Group ID, names and contributions require actual group records.
