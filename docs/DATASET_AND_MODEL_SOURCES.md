# Dataset and model source record

Recorded 25 November 2026 (Asia/Dhaka). See source_record.json for exact SHA-256 records.

## Supplied helmet model

The unchanged user-supplied best(2).pt is installed as models/best.pt. Its class map is 0: With Helmet, 1: Without Helmet, 2: licence. It does not detect people/motorcycles by class. The plate class is excluded from this dashboard's inference display and candidate generation.

Owner-provided training source: https://github.com/Thorfinn-009/Smart-Helmet-Detection-YOLOv8/blob/main/Helmet_Detection_Milestone_2.ipynb

Repository record: https://github.com/Thorfinn-009/Smart-Helmet-Detection-YOLOv8/blob/main/README.md

The public notebook was read as data and was not executed. The repository describes Roboflow Helmet Detection v6 balanced and a Kaggle input under /kaggle/input/datasets/sadiiamjad/helmet-detection-v6-balanced-dataset-yolov8. Its stated source count is 1,533 images, cleaned to 1,532 after removing one validation duplicate. These are repository-reported training details, not a fresh dataset inspection or raw-video accuracy measurement. Notebook training code uses 30 epochs, image size 640 and batch size 16 with AdamW; training was not repeated in this revision.

The supplied example YAML lists classes/local paths, not an exact original dataset export license. The notebook does not provide that missing license record. Similar-named datasets found elsewhere cannot establish this exact training input's terms. **Exact original dataset license/version remains unverified.** Preserve the original export README, license and data.yaml, record its exact source/version URL, and match them to the training input before marking proposal NFR-05 complete. No training images are included in this project.

## Added context detector

An official pretrained YOLOv8n COCO model supplies classes person=0 and motorcycle=3. Download source: https://github.com/ultralytics/assets/releases/download/v8.4.0/yolov8n.pt

Official model documentation: https://docs.ultralytics.com/models/yolov8/

Official repository/source and licensing information: https://github.com/ultralytics/ultralytics and https://www.ultralytics.com/license

The context weights are included so normal inference needs no automatic model download. Ultralytics publishes its source under AGPL-3.0 with an enterprise licensing option; retain upstream notices and consult the exact applicable upstream terms for reuse. The installed upstream AGPL notice is retained in third-party/ULTRALYTICS_AGPL-3.0.txt. This source record does not relicense the user's original training data or model.

## Evidence and privacy scope

The standard launcher binds to localhost. There is no login or multi-user access control; do not treat the local prototype as a publicly exposed production API. The package contains model weights and code, without saved user traffic, training images, faces/identity databases or case records. Inference is local after setup. Saved source clips and full-frame evidence still contain scene context: retain only footage needed for the authorized project and keep the data folder together when backing up.

The integration fixture used an already annotated project still repeated into a short clip. It is not distributed as a fresh labeled traffic dataset and cannot establish precision, recall or rider/passenger coverage.
