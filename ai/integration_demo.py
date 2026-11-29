"""
Step 6c - Trained model integration: end-to-end demo in the terminal
Toll booth project

Takes random TEST images (never seen in training) and drives them through the
toll booth controller: entry sensor -> AI -> payment -> barrier -> exit sensor.

Run:  python ai\\integration_demo.py            (8 vehicles)
      python ai\\integration_demo.py --n 30
      python ai\\integration_demo.py --verbose  (show every state change)
"""

import argparse
import json
import random

from torchvision import datasets

from data_prep import DATA_DIR, SPLIT_FILE
from toll_config import CATEGORY, FEE_EUR, SHORT_NAME
from toll_controller import State, TollController
from toll_predictor import TollPredictor

DT = 0.1  # seconds per PLC scan


def run_until(ctrl, condition, max_s=10.0):
    t = 0.0
    while not condition() and t < max_s:
        ctrl.tick(DT)
        t += DT
    return condition()


def drive_vehicle(ctrl, image, true_class):
    i = ctrl.inputs
    log_start = len(ctrl.log)

    # 1) vehicle arrives: camera picture + entry sensor
    i.camera_image = image
    i.entry_sensor = True
    run_until(ctrl, lambda: ctrl.state in (State.AWAITING_PAYMENT, State.MANUAL_CHECK))

    # 2) low confidence -> the operator looks at the camera and types the class
    manual = ctrl.state == State.MANUAL_CHECK
    if manual:
        i.operator_class = true_class
        run_until(ctrl, lambda: ctrl.state == State.AWAITING_PAYMENT)
    pred = ctrl.current
    shown = ctrl.outputs.display_text

    # 3) driver pays
    i.payment_ok = True
    run_until(ctrl, lambda: ctrl.state == State.VEHICLE_PASSING)
    i.entry_sensor = False
    i.payment_ok = False

    # 4) vehicle drives through the exit sensor
    i.exit_sensor = True
    ctrl.tick(DT)
    ctrl.tick(DT)
    i.exit_sensor = False
    run_until(ctrl, lambda: ctrl.state == State.IDLE)

    return pred, ctrl.ai_class, ctrl.ai_confidence, manual, shown, ctrl.log[log_start:]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=8)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    base = datasets.ImageFolder(DATA_DIR)
    test_idx = json.loads(SPLIT_FILE.read_text())["test"]
    random.seed(args.seed)
    chosen = random.sample(test_idx, args.n)

    predictor = TollPredictor()
    ctrl = TollController(predictor)
    print(f"Toll booth demo - {args.n} vehicles from the test set (device: {predictor.device})\n")
    print(f"{'#':>2}  {'true':<9} {'AI says':<9} {'conf':>6}  {'fee':>6}  {'lane':<6}  result")

    correct_class = correct_fee = 0
    expected = charged = 0.0
    for n, idx in enumerate(chosen, 1):
        path, label = base.samples[idx]
        true_class = base.classes[label]
        image = base.loader(path)

        pred, ai_class, ai_conf, manual, shown, events = drive_vehicle(ctrl, image, true_class)

        true_fee = FEE_EUR[CATEGORY[true_class]]
        expected += true_fee
        charged += pred.fee                         # fee actually charged (after operator)
        ok_class = ai_class == true_class           # judged on the AI answer only
        ok_fee = pred.fee == true_fee
        correct_class += ok_class
        correct_fee += ok_fee

        if manual:
            result = f"low confidence -> operator set {SHORT_NAME[pred.class_name]}"
        elif ok_class:
            result = "OK"
        elif ok_fee:
            result = "wrong class, correct fee"
        else:
            result = "WRONG FEE"
        print(f"{n:>2}  {SHORT_NAME[true_class]:<9} {SHORT_NAME[ai_class]:<9} "
              f"{ai_conf*100:5.1f}%  {pred.fee:5.2f}  {pred.lane:<6}  {result}")
        if args.verbose:
            print(f"      display: {shown}")
            for _, t, e in events:
                print(f"      t={t:6.1f}s  {e}")

    s = ctrl.stats
    print("\n=== Shift summary ===")
    print(f"Vehicles            : {s.vehicles}")
    print(f"AI correct type     : {correct_class}/{args.n}")
    print(f"Correct fee charged : {correct_fee}/{args.n}  (AI + operator)")
    print(f"Manual checks       : {s.manual_checks}")
    print(f"Revenue             : {charged:.2f} EUR (expected {expected:.2f} EUR)")
    print(f"Avg confidence      : {sum(s.confidences)/len(s.confidences)*100:.1f}%")
    print(f"Avg inference time  : {sum(s.inference_ms)/len(s.inference_ms):.1f} ms")


if __name__ == "__main__":
    main()