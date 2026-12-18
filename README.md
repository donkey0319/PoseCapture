## Pose Capture

This is a Blender addon that helps you capture motions in a video and copy the motions to a rig!

![alt text](docs/images/akali_demo.gif)

### Installation

On GitHub, click Code -> Download ZIP, then select the .zip file through Edit -> Preferences -> Add-ons -> Install. You do not need to extract it.

This addon requires the mediapipe library (which includes cv2) and a pose model. After enabling the addon, hover over the 3D Viewport, press **N**, open **PoseCapture** and click "Install Dependencies". Blender freezes for a short while during the download. You can also open the included "core/setup/dependencies.py" in Blender and run it.

The libraries are installed into your Blender user folder, so this also works when Blender itself is read-only (for example the snap package) and does not need administrator rights.

* Tested with Blender 5.3.1 and mediapipe 1.4.0 on Ubuntu 26.04.
* On Ubuntu you can install Blender with `sudo snap install blender --classic`

### How to use
##### Step 1. Choose the target armature

Press **N** in the 3D Viewport and open **PoseCapture**. Choose **Target** to automatically map the bones. Switching targets replaces the previous mapping.

For an existing target, click **Auto Retarget** to fill missing slots while keeping valid manual choices. Check the mapped count and adjust any slots using the bone pickers. The matcher recognizes Rigify human metarigs and common humanoid names such as Mixamo's LeftArm. Custom names may need manual selection.

* Note: The retargeting method is in accordance with the Blender metarig. Here is the diagram of how each bone should be retargeted: ![alt text](docs/images/bone_diagram.jpg)
    
##### Step 2.  Choose video and run.

![alt text](docs/images/dance_result.gif)

Expand **Bone Mapping** to review or edit the assignments. Click the folder beside **Video** to select an MP4, then click **Run Capture** to animate the target. You can reuse the selected file without browsing again.

* Note: Press ESC to interrupt playing the video.

### Project structure

```
__init__.py            Add-on info, lets Blender load core/
core/                  The Blender addon
  __init__.py          Registration
  ui/
    properties.py      Armature and bone mapping stored in the scene
    operators.py       "Run Capture" and "Install Dependencies" buttons
    panel.py           The "Pose Capture" panel
  capture/
    video.py           Reads the video and detects the pose in each frame
    preview.py         Preview window, run as a separate process
  retargeting/
    mapping.py         Matches armature bone names to capture slots
    retarget.py        Turns landmarks into bone rotations
    bone.py            Rotates and keyframes a single bone
    constants.py       Landmark indices
  setup/
    dependencies.py    Installs mediapipe and the pose model
docs/images/           Images for this README
```

For development, link this folder into Blender's add-ons folder and restart Blender after editing:

```
ln -s "$PWD" ~/.config/blender/5.3/scripts/addons/PoseCapture
```

#### Bugs:
Please let me know!
