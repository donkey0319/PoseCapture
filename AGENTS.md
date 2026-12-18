# PoseCapture

Blender add-on that detects poses in a video with MediaPipe and keyframes them onto an armature.

## Comment rules

- Do not add inline comments, neither at the end of a code line nor on their own line inside a function body.
- Comments, including docstrings, must take up no more than 10% of a file's lines.
- Comments only describe the overall structure: what a module, class or major function is for and how it fits with the rest. Do not explain individual lines, values or small concepts.
- Put these comments in module, class or function docstrings. If a detail needs explaining, use clearer names or extract a function instead.

## Layout

- `core/ui/`: scene properties, operators and the sidebar panel
- `core/capture/`: reads the video and detects poses; `preview.py` runs as a separate process
- `core/retargeting/`: maps bone names and turns landmarks into bone rotations
- `core/setup/`: installs MediaPipe and the pose model

See `README.md` for the per-file breakdown and how to link the add-on into Blender for development.

## Working in this code

- Code using `bpy` or `mathutils` only runs inside Blender. Restart Blender after editing.
- `cv2` and `mediapipe` are installed at runtime. Import them inside functions, after `dependencies.add_packages_to_path()`, so the add-on still loads before they are installed.
- Keep the project structure section of `README.md` current when adding, moving or removing files.
