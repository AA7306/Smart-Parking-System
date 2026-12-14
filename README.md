# Smart Parking System Using YOLOv8 and Raspberry Pi

An intelligent parking prototype that uses computer vision to detect cars, estimate parking-slot occupancy, and communicate the availability of parking spaces to a Raspberry Pi for gate and display control.

## Overview

The project is divided into two parts:

1. **Laptop-side vision system:** OpenCV captures frames from a configured camera. A custom-trained YOLOv8 model detects cars. The program checks whether each detected car's bounding-box centre falls inside one of the predefined parking-slot regions. It then sends the slot states to the Raspberry Pi using an HTTP POST request.
2. **Raspberry Pi-side controller:** A Flask server receives the slot states. The Raspberry Pi updates a 16x2 LCD and runs an ultrasonic-sensor loop. If an object is detected within the configured distance and parking is not full, the servo motor opens the gate temporarily.

This is a prototype. The parking-slot coordinates, camera position, network settings, GPIO wiring, and gate timing may need to be adjusted for a particular installation.

## Features

- Car detection using a custom-trained YOLOv8 model.
- Monitoring of three predefined parking slots: `S1`, `S2`, and `S3`.
- Visual indication of free and occupied slots in the laptop camera window.
- HTTP communication between the laptop and Raspberry Pi.
- Flask endpoints for receiving parking updates and retrieving current status.
- LCD display of the number of available spaces.
- Ultrasonic distance measurement for detecting an approaching object.
- Servo-controlled gate operation when parking is available.
- Configurable camera source and Raspberry Pi API URL through environment variables in `camera_slot.py`.

## System Architecture

```text
Camera
  |
  v
Laptop: OpenCV video capture
  |
  v
YOLOv8 car detection
  |
  v
Parking-slot occupancy check
  |
  v
HTTP POST /update
  |
  v
Raspberry Pi Flask server
  |
  +-------------------+
  |                   |
  v                   v
LCD availability   Ultrasonic sensor
                      |
                      v
                 Parking check
                      |
                      v
                  Servo gate
```

## Technologies

| Technology or component | Purpose |
|---|---|
| Python | Application programming language |
| Ultralytics YOLOv8 | Car object detection |
| OpenCV | Camera capture, frame processing, and display |
| Requests | HTTP communication from laptop to Raspberry Pi |
| Flask | HTTP server on Raspberry Pi |
| Raspberry Pi GPIO | Sensor and servo control |
| HC-SR04 | Distance measurement |
| Servo motor | Gate movement |
| RPLCD-compatible LCD | Parking availability display |

## Repository Structure

```text
parking_car_detector/
├── camera_slot.py
├── raspberry_code.py
├── train.py
├── data.yaml
├── requirements.txt
├── README.md
├── train/
│   ├── images/
│   └── labels/
├── valid/
│   ├── images/
│   └── labels/
├── test/
│   ├── images/
│   └── labels/
└── runs/
    └── detect/
        └── train/
            ├── results.png
            ├── confusion_matrix.png
            └── weights/
                ├── best.pt
                └── last.pt
```

The `runs/` directory may contain additional training plots and prediction samples. Keep the trained `best.pt` file in the location expected by `camera_slot.py` if you want to run detection using the supplied model.

## Dataset

The dataset was exported from Roboflow in YOLOv8 format.

- Dataset: [Parking Car Detector on Roboflow](https://universe.roboflow.com/alens-workspace-s7jbl/parking_car_detector)
- Dataset version: 1
- Export date: 9 March 2026
- Annotation format: YOLO
- Number of classes: 1
- Class name: `car`
- Image preprocessing: auto-orientation and resize to 640 x 640
- Augmentations recorded in the export: horizontal flip, rotation, and brightness adjustment
- Dataset license recorded in the export: CC BY 4.0

The files currently present in this repository contain:

| Split | Images | Labels |
|---|---:|---:|
| Training | 951 | 951 |
| Validation | 90 | 90 |
| Test | 44 | 44 |
| **Total in repository** | **1,085** | **1,085** |

The Roboflow export metadata reports 1,087 images, while the image files currently present in the three split folders total 1,085. Check the dataset export if the two missing files are expected to be included.

### Dataset configuration

Check `data.yaml` before training. For the directory structure shown above, its paths should point to the split folders inside the repository, for example:

```yaml
train: train/images
val: valid/images
test: test/images

nc: 1
names: ['car']
```

If you use a different dataset location, update these paths accordingly.

## Model and Training Results

The project uses YOLOv8 Nano (`yolov8n`) for car detection. The saved model weights are:

- `runs/detect/train/weights/best.pt`: best checkpoint from the recorded training run.
- `runs/detect/train/weights/last.pt`: final checkpoint from the recorded training run.

The recorded results at the end of the 80-epoch run are:

| Metric | Recorded value |
|---|---:|
| Precision | 1.0000 |
| Recall | 0.9889 |
| mAP@50 | 0.9950 |
| mAP@50-95 | 0.8828 |

These are the values recorded in the training results file. They are not a guarantee of performance in a different camera setup or real parking environment.

### Training script note

The supplied `train.py` currently loads `runs/detect/train/weights/last.pt` and uses `resume=True`. Therefore, it is configured to resume the existing training run and requires the corresponding checkpoint and training files. It is not a clean first-time training script for a fresh clone. To train from scratch using pretrained YOLOv8 weights, update `train.py` to load a pretrained model such as `yolov8n.pt` and remove the resume setting. Do not run training if you only want to use the already-trained `best.pt` model.

## Requirements

### Laptop / computer

- Python 3.9 or a compatible Python version supported by the installed Ultralytics release.
- A webcam, USB camera, or compatible IP camera stream.
- The trained model file at `runs/detect/train/weights/best.pt`.
- Network access to the Raspberry Pi if hardware communication is required.

Install the main laptop-side packages:

```bash
pip install ultralytics opencv-python requests
```

### Raspberry Pi

- Raspberry Pi with Raspberry Pi OS.
- HC-SR04 ultrasonic sensor.
- Servo motor.
- Compatible 16x2 LCD.
- Required wiring and power supply.

Install the Python packages in a Raspberry Pi environment compatible with your OS and GPIO setup:

```bash
pip install Flask RPLCD
```

Install and configure the GPIO library appropriate for your Raspberry Pi OS version. The script currently imports `RPi.GPIO`; that package may not be available through a normal pip installation on every OS version.

The repository's current `requirement.txt` contains a broad environment package list and is not a minimal project-specific dependency file. The commands above list the main packages used by the two application scripts. Consider maintaining separate laptop and Raspberry Pi dependency files for reproducible setup.

## Configuration

### 1. Camera source

`camera_slot.py` reads the camera source from the `PARKING_CAMERA_SOURCE` environment variable. If it is not set, it uses camera index `0`.

Examples:

| Camera type | Example value |
|---|---|
| Default laptop webcam | `0` |
| Second local camera | `1` |
| IP camera | The camera's actual video-stream URL |
| Phone camera app | The video-stream URL provided by the app |

The script converts a numeric value such as `0` or `1` to an integer. A URL remains a string.

### 2. Raspberry Pi API URL

`camera_slot.py` reads the Raspberry Pi endpoint from `PARKING_PI_URL`. Set it to the Raspberry Pi's reachable IP address and the Flask route:

```text
http://<RASPBERRY_PI_IP>:5000/update
```

The fallback value in the updated `camera_slot.py` is `http://127.0.0.1:5000/update`. This address refers to the same computer running the laptop script, so replace it when the Flask server is running on a separate Raspberry Pi.

### Windows PowerShell example

```powershell
$env:PARKING_CAMERA_SOURCE="0"
$env:PARKING_PI_URL="http://192.168.1.100:5000/update"
```

Replace `192.168.1.100` with the actual Raspberry Pi IP address. These commands apply to the current PowerShell session. You can also configure the variables in your operating system or a launcher script.

**Important:** The camera stream URL and Raspberry Pi API URL serve different purposes. Do not use the `/update` API endpoint as the camera video source.

## Running the Project

Run the Raspberry Pi server and laptop detection program in separate terminals or on their respective devices.

### 1. Start the Raspberry Pi server

On the Raspberry Pi, run:

```bash
python raspberry_code.py
```

The Flask server is configured to listen on port `5000` on all network interfaces.

### 2. Start the laptop-side detection program

After setting the camera source and Raspberry Pi URL, run:

```bash
python camera_slot.py
```

The laptop program captures frames, runs car detection, checks the predefined parking regions, displays the results, and posts the slot states to the Raspberry Pi.

Press `q` in the camera display window to exit.

## API Endpoints

The Raspberry Pi Flask application defines the following endpoints:

| Endpoint | Method | Description |
|---|---|---|
| `/update` | POST | Receives a JSON object containing the status of `S1`, `S2`, and `S3`. |
| `/status` | GET | Returns the current slot data, parking-full flag, and servo angle. |

Example request body for `/update`:

```json
{
  "S1": true,
  "S2": false,
  "S3": false
}
```

In this project, `true` means occupied and `false` means free.

## Parking-Slot Detection Logic

The laptop-side program defines three rectangular parking regions in `camera_slot.py`:

```python
SLOTS = {
    "S1": (50, 100, 200, 350),
    "S2": (250, 100, 400, 350),
    "S3": (450, 100, 600, 350)
}
```

For each detected car, the program calculates the centre of its bounding box. If that centre falls inside a slot rectangle, the corresponding slot is marked as occupied.

The slot coordinates are examples tied to a particular camera view. Adjust them to match the camera position and the parking layout being monitored. This centre-point method is a simple region-based occupancy check; it is not a dedicated parking-space segmentation model.

## Raspberry Pi Hardware Logic

The current Raspberry Pi script uses the following BCM GPIO assignments:

| Component signal | BCM GPIO |
|---|---:|
| Ultrasonic TRIG | 23 |
| Ultrasonic ECHO | 24 |
| Servo signal | 18 |
| LCD RS | 25 |
| LCD Enable | 8 |
| LCD data pins | 7, 1, 12, 16 |

Verify all wiring against your actual circuit before powering the system. The HC-SR04 ECHO pin may output 5 V; use an appropriate voltage divider or level shifter to protect a Raspberry Pi GPIO input.

The gate loop checks the ultrasonic sensor. When the measured distance is 10 cm or less and the parking-full flag is false, the script moves the servo to 90 degrees, waits, and returns it to 0 degrees. If all configured slots are occupied, the gate remains closed.

## Limitations

- The current laptop script monitors three fixed parking regions.
- Slot coordinates need manual calibration for each camera view.
- Occupancy is determined using the centre of a detected car's bounding box, so vehicles near slot boundaries may be misclassified.
- Detection quality depends on camera placement, lighting, occlusion, and image quality.
- The ultrasonic sensor detects nearby objects; it does not identify whether an object is a car.
- The laptop and Raspberry Pi must be able to communicate over the network.
- The Raspberry Pi code uses GPIO and LCD libraries that depend on compatible hardware and operating-system configuration.
- The current Flask server is a local-network prototype and does not implement authentication.

## Possible Future Improvements

- Configurable parking-slot regions through a calibration interface.
- A web or mobile dashboard for parking availability.
- Vehicle entry and exit tracking.
- Number-plate recognition.
- Support for multiple cameras and larger parking areas.
- Improved occupancy estimation using slot-specific geometry or segmentation.
- Authentication and stronger network security for the Raspberry Pi API.

## Author

**Alen Alex**  
GitHub: [AA7306](https://github.com/AA7306)

## Acknowledgements

- [Ultralytics](https://docs.ultralytics.com/) for the YOLO framework.
- [Roboflow](https://roboflow.com/) for dataset hosting and export tools.

Refer to the dataset's CC BY 4.0 terms and retain appropriate attribution when sharing or modifying the dataset.
