# models/

The AI models aren't stored on GitHub (they're big). Download them once from the project folder:

```bash
# phone detection
curl -L -o models/efficientdet_lite0.tflite https://storage.googleapis.com/mediapipe-models/object_detector/efficientdet_lite0/float16/1/efficientdet_lite0.tflite

# hand tracking (gestures)
curl -L -o models/hand_landmarker.task https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task

# offline speech recognition (~40 MB)
curl -L -o models/vosk.zip https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip
cd models && unzip vosk.zip && cd ..
```
