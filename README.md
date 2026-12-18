## Pose Capture

This is a Blender addon that helps you capture motions in a video and copy the motions to a rig!

![alt text](docs/images/akali_demo.gif)

### Installation

On GitHub, click Code -> Download ZIP, then select the .zip file through Edit -> Preferences -> Add-ons -> Install. You do not need to extract it.

This addon requires the mediapipe library (which includes cv2) and a pose model. After enabling the addon, hover over the 3D Viewport, press **N**, open **PoseCapture** and click "Install Dependencies" under **Mocap**. Blender freezes for a short while during the download. You can also open the included "core/setup/dependencies.py" in Blender and run it.

The libraries are installed into your Blender user folder, so this also works when Blender itself is read-only (for example the snap package) and does not need administrator rights.

* Tested with Blender 5.3.1 and mediapipe 1.4.0 on Ubuntu 26.04.
* On Ubuntu you can install Blender with `sudo snap install blender --classic`

### How to use
##### Step 1. Choose the target armature

Press **N** in the 3D Viewport and open **PoseCapture**. Under **Rig Settings**, choose **Target** to automatically map the bones. Switching targets replaces the previous mapping.

For an existing target, click **Auto Retarget** to fill missing slots while keeping valid manual choices. Check the mapped count and expand **Bone Mapping** to adjust any slots using the bone pickers. The matcher recognizes Rigify human metarigs and common humanoid names such as Mixamo's LeftArm. Custom names may need manual selection.

* Note: The retargeting method is in accordance with the Blender metarig. Here is the diagram of how each bone should be retargeted: ![alt text](docs/images/bone_diagram.jpg)
    
##### Step 2.  Choose video and run.

![alt text](docs/images/dance_result.gif)

Under **Mocap**, click the folder beside **Video** to select an MP4, then click **Run Capture** to animate the target. You can reuse the selected file without browsing again.

* Note: Press ESC to interrupt playing the video. The frames detected so far are still animated.
* The rig is animated once the whole video has been read, because smoothing needs the complete motion.
* **Smooth** removes jitter with a Butterworth filter that does not delay the motion. Lower **Cutoff** for a smoother result (6 Hz suits normal movement), or raise it to 8-12 Hz to keep fast motion such as dance.
* **Root Motion** moves the rig through the scene with the person, and is added when the capture ends. It needs a still camera. Turn it off to animate the rig in place. It does three things:
  * The pelvis follows the person sideways and through jumps and crouches.
  * The rig is raised or lowered so its feet meet the floor, which is the height of the rig's soles in its rest pose. Only the feet are checked, not hands or knees.
  * Each foot is held still while it rests on the ground in the video. The hips still follow the video and the knees bend to fit. The result is saved as normal keyframes, so the rig needs no IK controls.
* **Toward / Away** also estimates movement toward or away from the camera. This is less accurate, so it is off by default.

### Project structure

```
__init__.py            Add-on info, lets Blender load core/
core/                  The Blender addon
  __init__.py          Registration
  ui/
    properties.py      Armature and bone mapping stored in the scene
    operators.py       "Run Capture" and "Install Dependencies" buttons
    panel.py           The "Rig Settings" and "Mocap" panels
  capture/
    video.py           Reads the video and detects the pose in each frame
    smoothing.py       Removes jitter from the detected landmarks
    preview.py         Preview window, run as a separate process
  retargeting/
    mapping.py         Matches armature bone names to capture slots
    solver.py          Turns landmarks into bone rotations
    travel.py          Estimates movement through the scene
    floor.py           Keeps the feet on the floor
    contact.py         Detects when each foot rests on the ground
    legs.py            Pins resting feet and solves the legs with IK
    retarget.py        Poses and keyframes the armature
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
