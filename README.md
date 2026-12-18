## Pose Capture

This is a Blender addon that helps you capture motions in a video and copy the motions to a rig!

![alt text](images/akali_demo.gif)

### Installation

You can simply download this .zip file and select it through Edit -> Preferences -> Add-ons -> Install.

This addon requires the mediapipe library (which includes cv2) and a pose model. After enabling the addon, select an armature, open the "Pose Capture" tab in the "data" properties and click "Install Dependencies". Blender freezes for a short while during the download. You can also open the included "installations.py" in Blender and run it.

The libraries are installed into your Blender user folder, so this also works when Blender itself is read-only (for example the snap package) and does not need administrator rights.

* Tested with Blender 5.3.1 and mediapipe 1.4.0 on Ubuntu 26.04.
* On Ubuntu you can install Blender with `sudo snap install blender --classic`

### How to use
##### Step 1.  Select your armature and  retargeting bones.

![alt text](images/armature_select.gif)

The addon will be in the "data" properties. After installation, you would see a "Pose Capture" tab where you could choose the armature and select each bone for retargeting.

* Note: The retargeting method is in accordance with the Blender metarig. Here is the diagram of how each bone should be retargeted: ![alt text](images/bone_diagram.jpg)
    
##### Step 2.  Choose video and run.

![alt text](images/dance_result.gif)

There is a "Run on MP4 File" button in the tab. You could choose a video in your computer, and the program will automatically detect the pose of the video, and then copy the animation in the video to the armature selected.

* Note: Press ESC to interrupt playing the video.

#### Bugs:
Please let me know!
