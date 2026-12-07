import requests
import csv
from datetime import date
import time
import pandas as pd

YEAR: int = 2025
COLUMNS: list = ["month", 
                 "date", 
                 "day_of_week", 
                 "hour", 
                 "pickup_zone", 
                 "pickup_count", 
                 "passenger_count", 
                 "avg_trip_distance"]

def get_data(location_id):
    t = time.localtime()
    cur_time = time.strftime("%H:%M:%S", t)
    print(f'[{cur_time}]: fetching data location ID: {location_id}')

    url = 'https://data.cityofnewyork.us/resource/irx2-vgm4.csv'

    limit = 100000
    offset, total_rows = 0, 0

    with open('processing.csv', 'w', newline='') as f:
        writer = csv.writer(f)

        writer.writerow([
            "tpep_pickup_datetime",
            "pulocationid",
            "passenger_count",
            "trip_distance"
        ])

        while True:
            params = {
                "$select": "tpep_pickup_datetime,pulocationid,passenger_count,trip_distance",
                "$where": f"pulocationid in({location_id})",
                "$order": "tpep_pickup_datetime ASC, :id ASC",
                "$limit": limit,
                "$offset": offset
            }

            # Request current batch until sucess
            while True:
                try:
                    res = requests.get(url, params=params, timeout=(10, 300))
                    res.raise_for_status()
                    break
                except requests.exceptions.RequestException as e:
                    t = time.localtime()
                    cur_time = time.strftime("%H:%M:%S", t)
                    print(f'[{cur_time}]: ERROR: {e}, OFFSET: {offset}, trying again in 1 min')
                    time.sleep(60)

            reader = csv.reader(res.text.splitlines())
            next(reader, None)

            cur_batch_count = 0

            for row in reader:
                writer.writerow(row)
                cur_batch_count += 1

            total_rows += cur_batch_count
            f.flush()

            t = time.localtime()
            cur_time = time.strftime("%H:%M:%S", t)
            print(f'[{cur_time}]: Location {location_id} --- Batch {cur_batch_count} --- Total Rows {total_rows}')

            if cur_batch_count < limit:
                break

            offset += limit

        t = time.localtime()
        cur_time = time.strftime("%H:%M:%S", t)
        print(f'[{cur_time}]: Data fetched for Location ID {location_id}')



def process_data(filename):
    t = time.localtime()
    cur_time = time.strftime("%H:%M:%S", t)
    print(f"[{cur_time}]: process_data started...")
    # "month", "date", "day_of_week", "hour", "pickup_zone", "pickup_count", "passenger_count", "avg_trip_distance"


    with open('aggregate.csv', 'w', newline='') as output:
        writer = csv.writer(output)
        writer.writerow(["month", "date", "day_of_week", "hour", "pickup_zone", "pickup_count", "passenger_count", "avg_trip_distance"])

    count = 0

    df = pd.read_csv(filename)
    df["passenger_count"] = df["passenger_count"].fillna(1.0).replace(0.0, 1.0)
    df.to_csv(filename, index=False, header=True)

    with open(filename, 'r') as f:
        reader = csv.reader(f)
        next(reader, None)
        cur_passenger_sum, cur_trip_dist_sum, cur_mon, cur_date, cur_hour, cur_count, trip_vals = 0, 0, 0, 0, 0, 0, 0
        for row in reader:
            if len(row) != 4:
                continue
            if not row[2].strip():
                    row[2] = '1.0'
            if any(not item.strip() for item in row):
                continue
            timestamp, zone, passenger_count, trip_distance = row[0], row[1], float(row[2]), float(row[3])
            month, date, hour = int(timestamp[5:7]), int(timestamp[8:10]), int(timestamp[11:13])
            day = get_day_of_week(month, date)

            if count == 0:
                cur_mon, cur_date, cur_hour = month, date, hour


            if month == cur_mon and date == cur_date and hour == cur_hour:
                cur_count += 1
                cur_passenger_sum += passenger_count
                if trip_distance > 0:
                    cur_trip_dist_sum += trip_distance
                    trip_vals += 1
            else:
                day = get_day_of_week(cur_mon, cur_date)
                if trip_vals > 0:
                    d_avg = round(cur_trip_dist_sum / trip_vals, 3)
                else:
                    d_avg = 0.0
                with open('aggregate.csv', 'a', newline='') as output:
                    writer = csv.writer(output)
                    writer.writerow([cur_mon, cur_date, day, cur_hour, zone, cur_count, cur_passenger_sum, d_avg])
                cur_mon = month
                cur_date = date
                cur_hour = hour
                cur_passenger_sum, cur_count, trip_vals = passenger_count, 1, 0
                
                if trip_distance > 0:
                    cur_trip_dist_sum = trip_distance
                    trip_vals += 1
            count += 1
        if cur_count > 0:
            day = get_day_of_week(cur_mon, cur_date)
            if trip_vals > 0:
                d_avg = round(cur_trip_dist_sum / trip_vals, 3)
            else:
                d_avg = 0.0
            with open('aggregate.csv', 'a', newline='') as output:
                writer = csv.writer(output)
                writer.writerow([cur_mon, cur_date, day, cur_hour, zone, cur_count, cur_passenger_sum, d_avg])

    t = time.localtime()
    cur_time = time.strftime("%H:%M:%S", t)
    print(f"[{cur_time}]: process_data finished: {count} rows")
    return
            
def write_to_master(writer):
    t = time.localtime()
    cur_time = time.strftime("%H:%M:%S", t)
    print(f"[{cur_time}]: writing to master file...")
    with open('cleaned.csv', 'r') as input:
            reader = csv.reader(input)
            next(reader, None)
            writer.writerows(reader)

    t = time.localtime()
    cur_time = time.strftime("%H:%M:%S", t)
    print(f"[{cur_time}]: finished writing to master file")
    return

def get_day_of_week(month, day):
    return date(YEAR, month, day).strftime("%A")

def clean_csv(filename, loc_id):
    t = time.localtime()
    cur_time = time.strftime("%H:%M:%S", t)
    print(f"[{cur_time}]: cleaning CSV...")
    df = pd.read_csv(filename)
    df = df.dropna()
    df = df.groupby(
        ["month", "date", "day_of_week", "hour", "pickup_zone"],
        as_index = False
    ).agg({
        "pickup_count": "sum",
        "passenger_count": "sum",
        "avg_trip_distance": "mean"
    })

    df["avg_trip_distance"] = df["avg_trip_distance"].round(3)
    df = df.sort_values(["pickup_zone", "month", "date", "hour"])

    # fill missing hours
    df["timestamp"] = pd.to_datetime({
        "year": YEAR,
        "month": df["month"],
        "day": df["date"],
        "hour": df["hour"]
    })

    all_hours = pd.date_range(
        start = f"{YEAR}-01-01 00:00:00",
        end = f"{YEAR}-12-31 23:00:00",
        freq="h"
    )

    df = df.set_index("timestamp").reindex(all_hours)

    df["pickup_count"] = df["pickup_count"].fillna(0).astype(int)
    df["passenger_count"] = df["passenger_count"].fillna(0.0)
    df["avg_trip_distance"] = df["avg_trip_distance"].fillna(0.0)

    df["month"] = df.index.month
    df["date"] = df.index.day
    df["day_of_week"] = df.index.day_name()
    df["hour"] = df.index.hour
    df["pickup_zone"] = loc_id

    df.to_csv("cleaned.csv", index=False, header=True)

    t = time.localtime()
    cur_time = time.strftime("%H:%M:%S", t)
    print(f"[{cur_time}]: finished cleaning CSV")
    return

def main():
    t = time.localtime()
    cur_time = time.strftime("%H:%M:%S", t)
    print(f"[{cur_time}]: running main...")

    with open('nyc_taxi.csv', 'a', newline='') as output:
        writer = csv.writer(output)

        for i in range(250, 264):
            get_data(i)
            process_data('processing.csv')
            clean_csv("aggregate.csv", i)
            write_to_master(writer)

            output.flush()
            t = time.localtime()
            cur_time = time.strftime("%H:%M:%S", t)
            print(f"[{cur_time}]: finished location ID: {i}")
            time.sleep(15)


if __name__ == "__main__":
    main()
