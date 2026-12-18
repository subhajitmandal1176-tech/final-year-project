
import time

LANES = ["lane1", "lane2", "lane3", "lane4"]


def get_traffic_density(vehicle_count):

    if vehicle_count == 0:
        return "NO TRAFFIC", 0

    elif vehicle_count <= 50:
        return "LOW", 15

    elif vehicle_count <= 100:
        return "HIGH", 45

    elif vehicle_count <= 150:
        return "VERY HIGH", 75

    else:
        return "EXTREME", 90


def generate_signal_plan(lane_results):

    signal_plan = []

    for lane in LANES:

        result = lane_results.get(lane, {})
        vehicle_count = result.get("total_vehicles", 0)

        density, green_time = get_traffic_density(
            vehicle_count
        )

        signal_plan.append({
            "lane": lane,
            "vehicle_count": vehicle_count,
            "density": density,
            "green_time": green_time,
            "signal": "RED"
        })

    signal_plan.sort(
        key=lambda x: x["vehicle_count"],
        reverse=True
    )

    return signal_plan


def run_signal_cycle(lane_results):

    signal_plan = generate_signal_plan(lane_results)

    print("\n===== DYNAMIC TRAFFIC SIGNAL SYSTEM =====")

    for lane_data in signal_plan:

        lane = lane_data["lane"]
        count = lane_data["vehicle_count"]
        green_time = lane_data["green_time"]

        if count == 0:
            print(f"{lane.upper()} : NO TRAFFIC - RED")
            continue

        print("\n------------------------------")
        print("ACTIVE LANE:", lane.upper())
        print("VEHICLE COUNT:", count)
        print("DENSITY:", lane_data["density"])
        print("GREEN TIME:", green_time, "seconds")

        for remaining in range(green_time, 0, -1):
            print(
                f"{lane.upper()} GREEN: {remaining} seconds",
                end="\r"
            )
            time.sleep(1)

        print(f"\n{lane.upper()} : RED SIGNAL")

    print("\n===== SIGNAL CYCLE COMPLETED =====")
