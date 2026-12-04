# Dashboard update 2.1.0

The interface now has two workspaces: Analysis and Saved cases. Academic labels, slogans, decorative step numbers and repeated explanations have been removed. Detection details and setup help remain available when needed. Saved cases provides a wider record list, full-frame evidence, image downloads, notes and review status. Export CSV downloads every record matching the current filters.

## Update an existing Windows installation

Use `HelmetGuard_Dashboard_Update.zip` if the application already runs. This package contains the complete backend, React source and prebuilt interface, plus developer package metadata and this guide. It includes the earlier Windows preview-file repair.

1. Stop the running server with Ctrl+C. Wait for `Application shutdown complete`, `Finished server process` and the command prompt to return.
2. Extract the update ZIP to a temporary folder.
3. Copy the extracted `backend`, `src` and `dist` folders, `package.json` and `package-lock.json` into the existing project folder containing `launch.py`. Merge folders and choose Replace for matching files. You can also copy the included `docs` folder for this guide.
4. Keep the existing `data`, `.venv` and `models` folders. The update does not contain or replace them. It also leaves dependency requirements and the launcher unchanged, so it preserves the working OpenCV setup.
5. Open Command Prompt in the existing project folder and run:

```bat
cd /d "C:\Users\BatmancDx\HelmetGuard_React_Full_Project\HelmetGuard"
py -3.12 launch.py
```

If your project is in a different folder, use that folder's path. Keep the terminal open. Visit `http://127.0.0.1:8000` and press Ctrl+F5 to load the updated interface. `http://127.0.0.1:8000/api/health` should report version `2.1.0`.

Node.js and rebuilding React are unnecessary for this update because `dist` is included. Installing the full project into a new folder starts with empty storage; use this update over the existing installation to keep using its cases.

## Find and download saved cases

1. Analyze a video. An explicit no-helmet detection meeting the confidence, image-quality and motorcycle-association rules is saved automatically as Pending.
2. Select **Saved cases** in the header. It opens records across videos. Clear search, status and time filters if a record is hidden.
3. Select a row. **View image** opens full evidence and **Download image** saves its JPEG. Add a note or choose Pending, Confirmed or Dismissed; those changes persist.
4. Use **Export CSV** to download matching case metadata. CSV includes image links, not embedded images.

The metadata is in `data/helmetguard.sqlite3`; full-frame and cropped JPEGs are in `data/evidence`. Keep the complete data directory together. Closing the browser or restarting the server does not remove these records. The app does not upload them to the hosted interface preview. To transfer every record and image together, stop the server and use the backup instructions in README.md.

If no cases appear after clearing filters, the run may not have produced a qualifying no-helmet detection. Helmet-positive, uncertain, below-threshold and unassociated detections are not saved as cases. Confirming a case is a review action; it is not the step that first saves it.
