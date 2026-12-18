
from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, jsonify
)
from werkzeug.utils import secure_filename
from pathlib import Path
from datetime import datetime
import uuid
import time
import math

from object_detection import process_video
from traffic_signal_control import (
    generate_signal_plan,
    get_traffic_density
)

app = Flask(__name__)

app.secret_key = "smart_traffic_project_key"

BASE_DIR = Path(__file__).resolve().parent

UPLOAD_FOLDER = BASE_DIR / "uploads"
PROCESSED_FOLDER = BASE_DIR / "static" / "processed"

app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024

ALLOWED_EXTENSIONS = {"mp4", "avi", "mov", "mkv"}

LANES = ["lane1", "lane2", "lane3", "lane4"]

# Create required folders
for lane in LANES:
    (UPLOAD_FOLDER / lane).mkdir(parents=True, exist_ok=True)

PROCESSED_FOLDER.mkdir(parents=True, exist_ok=True)


# Store latest results for all lanes
lane_results = {}

# Signal cycle start time
cycle_started_at = time.time()


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def get_signal_status():

    signal_plan = generate_signal_plan(lane_results)

    # Exclude lanes without traffic
    active_plan = [
        item for item in signal_plan
        if item["vehicle_count"] > 0
    ]

    if not active_plan:
        return {
            "active_lane": None,
            "signals": {
                lane: {
                    "signal": "RED",
                    "remaining": 0,
                    "green_time": 0,
                    "density": "NO TRAFFIC",
                    "vehicle_count": 0
                }
                for lane in LANES
            }
        }

    total_cycle_time = sum(
        item["green_time"] for item in active_plan
    )

    elapsed = int(time.time() - cycle_started_at)

    if total_cycle_time > 0:
        cycle_position = elapsed % total_cycle_time
    else:
        cycle_position = 0

    active_lane = None
    remaining_time = 0

    for item in active_plan:

        green_time = item["green_time"]

        if cycle_position < green_time:
            active_lane = item["lane"]
            remaining_time = green_time - cycle_position
            break

        cycle_position -= green_time

    signals = {}

    for item in signal_plan:

        lane = item["lane"]

        if lane == active_lane:
            signal = "GREEN"
            remaining = remaining_time
        else:
            signal = "RED"
            remaining = 0

        signals[lane] = {
            "signal": signal,
            "remaining": remaining,
            "green_time": item["green_time"],
            "density": item["density"],
            "vehicle_count": item["vehicle_count"]
        }

    return {
        "active_lane": active_lane,
        "signals": signals
    }


@app.route("/")
def index():

    total_vehicles = sum(
        result.get("total_vehicles", 0)
        for result in lane_results.values()
    )

    active_lanes = sum(
        1 for result in lane_results.values()
        if result.get("total_vehicles", 0) > 0
    )

    highest_traffic = 0

    if lane_results:
        highest_traffic = max(
            result.get("total_vehicles", 0)
            for result in lane_results.values()
        )

    return render_template(
        "index.html",
        lanes=LANES,
        lane_results=lane_results,
        total_vehicles=total_vehicles,
        active_lanes=active_lanes,
        highest_traffic=highest_traffic,
        emergency_alerts=0
    )


@app.route("/upload/<lane>", methods=["POST"])
def upload_video(lane):

    global cycle_started_at

    print("\nUPLOAD REQUEST RECEIVED:", lane)

    if lane not in LANES:
        flash("Invalid lane selected.")
        return redirect(url_for("index"))

    if "video" not in request.files:
        flash("No video file selected.")
        return redirect(url_for("index"))

    video = request.files["video"]

    if video.filename == "":
        flash("Please select a video file.")
        return redirect(url_for("index"))

    if not allowed_file(video.filename):
        flash("Invalid format! Upload MP4, AVI, MOV or MKV.")
        return redirect(url_for("index"))

    try:

        original_name = secure_filename(video.filename)

        unique_id = uuid.uuid4().hex

        saved_filename = f"{unique_id}_{original_name}"

        input_path = UPLOAD_FOLDER / lane / saved_filename

        output_filename = f"{unique_id}_processed.mp4"

        output_path = PROCESSED_FOLDER / output_filename

        # Save uploaded video
        video.save(str(input_path))

        print("VIDEO SAVED:", input_path)

        flash(f"{lane.upper()} video uploaded successfully.")

        # Process video using YOLOv8 and ByteTrack
        print("STARTING VIDEO PROCESSING...")

        result = process_video(
            str(input_path),
            str(output_path)
        )

        # Get vehicle count
        vehicle_count = int(result.get("total_vehicles", 0))

        # Calculate density and green time
        density, green_time = get_traffic_density(vehicle_count)

        # Store correct results
        result["total_vehicles"] = vehicle_count
        result["density"] = density
        result["green_time"] = green_time
        result["output_video_url"] = url_for(
            "static",
            filename=f"processed/{output_filename}"
        )

        result["lane"] = lane

        lane_results[lane] = result

        # Restart signal cycle after new video processing
        cycle_started_at = time.time()

        print("--------------------------------")
        print("LANE:", lane.upper())
        print("VEHICLE COUNT:", vehicle_count)
        print("TRAFFIC DENSITY:", density)
        print("GREEN SIGNAL TIME:", green_time)
        print("PROCESSING COMPLETED")
        print("--------------------------------")

        flash(
            f"{lane.upper()}: {vehicle_count} vehicles, "
            f"{density} density, {green_time} seconds green time."
        )

    except Exception as error:

        print("PROCESSING ERROR:", str(error))

        flash(f"Error processing {lane.upper()} video: {error}")

    return redirect(url_for("index"))


@app.route("/api/status")
def api_status():

    return jsonify(get_signal_status())


@app.errorhandler(413)
def file_too_large(error):

    flash("File is too large. Maximum upload size is 500 MB.")

    return redirect(url_for("index"))


if __name__ == "__main__":

    print("SMART TRAFFIC MANAGEMENT SYSTEM STARTED")

    app.run(
        debug=True,
        use_reloader=False
    )
