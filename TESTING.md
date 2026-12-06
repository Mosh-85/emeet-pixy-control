# Test checklist

Automated tests (with PySide6 installed):

```bash
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v
```

On a machine with a PIXY connected:

1. Launch the app in the foreground and from the background service. Confirm
   the detected camera is named, privacy starts enabled and no preview starts
   automatically.
2. Turn privacy off and select the physical EMEET PIXY in Meet or OBS. Confirm
   video works while pan, tilt, tracking and other controls remain available.
   Test face tracking with your face in view and turn tracking off for manual
   movement. Confirm a tracking selection made during privacy takes effect
   after privacy is turned off.
3. Close the other app, start the in-app preview, and verify resolution
   selection. Release preview and confirm the other app can open the camera.
4. Enable privacy while preview is running. Confirm the preview is released
   and turning privacy off does not automatically reopen it.
5. Test tray shortcuts, saved settings, reconnecting the camera and reboot.
6. On an existing installation, run `./install.sh` and confirm the old
   `emeet-pixy-virtual-camera.service` is removed and the physical camera works.
7. Optionally test `./uninstall.sh` and reinstall afterward.
