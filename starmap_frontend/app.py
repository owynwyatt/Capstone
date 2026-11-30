from flask import Flask, render_template, request, jsonify
import pandas as pd
import numpy as np
from pathlib import Path

from astropy.coordinates import SkyCoord, EarthLocation, AltAz, FK5
from astropy.time import Time
from astropy.utils import iers
import astropy.units as u

iers.conf.auto_download = False

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent
STAR_FILE = BASE_DIR / "bsc5.csv"
CONSTELLATION_FILE = BASE_DIR / "ConstellationLines.csv"

CONSTELLATION_NAMES = {
    "And": "Andromeda", "Aql": "Aquila", "Aqr": "Aquarius",
    "Ari": "Aries", "Aur": "Auriga", "Boo": "Bootes",
    "Cnc": "Cancer", "CMa": "Canis Major", "CMi": "Canis Minor",
    "Cas": "Cassiopeia", "Cyg": "Cygnus", "Gem": "Gemini",
    "Leo": "Leo", "Lyr": "Lyra", "Ori": "Orion", "Peg": "Pegasus",
    "Per": "Perseus", "Sgr": "Sagittarius", "Sco": "Scorpius",
    "Tau": "Taurus", "UMa": "Ursa Major", "UMi": "Ursa Minor",
    "Vir": "Virgo"
}


def load_stars():
    if not STAR_FILE.exists():
        raise FileNotFoundError(
            "bsc5.csv was not found. Place it in the same folder as app.py."
        )

    df = pd.read_csv(STAR_FILE)

    df["RA_hours"] = (
        pd.to_numeric(df["RA_J2000_Hours"], errors="coerce")
        + pd.to_numeric(df["RA_J2000_Minutes"], errors="coerce") / 60
        + pd.to_numeric(df["RA_J2000_Seconds"], errors="coerce") / 3600
    )

    df["Dec_degrees"] = (
        pd.to_numeric(df["Dec_J2000_Degrees"], errors="coerce")
        + pd.to_numeric(df["Dec_J2000_Minutes"], errors="coerce") / 60
        + pd.to_numeric(df["Dec_J2000_Seconds"], errors="coerce") / 3600
    )

    df["Dec_degrees"] *= df["Dec_J2000_Sign"].map(
        lambda sign: -1 if str(sign).strip() == "-" else 1
    )

    df["Visual_Magnitude"] = pd.to_numeric(
        df["Visual_Magnitude"], errors="coerce"
    )
    df["HR"] = pd.to_numeric(df["HR"], errors="coerce")
    df = df.dropna(subset=["RA_hours", "Dec_degrees", "HR"]).copy()
    return df


def load_constellation_lines(visible_hr):
    if not CONSTELLATION_FILE.exists():
        raise FileNotFoundError(
            "ConstellationLines.csv was not found. Place it in the same folder as app.py."
        )

    data = pd.read_csv(CONSTELLATION_FILE, skipinitialspace=True)
    required = {"abr", "nr"}
    if not required.issubset(data.columns):
        raise ValueError(
            "ConstellationLines.csv must contain 'abr' and 'nr' columns, "
            "plus star columns named s01, s02, s03, etc. "
            f"Found: {', '.join(map(str, data.columns))}"
        )

    visible_by_hr = visible_hr.set_index("HR").to_dict("index")
    lines = []
    labels = []

    for _, constellation in data.iterrows():
        abbreviation = str(constellation.get("abr", "")).strip()
        if not abbreviation or abbreviation.lower() == "nan":
            continue

        try:
            count = int(float(constellation["nr"]))
        except (TypeError, ValueError):
            continue

        star_ids = []
        for i in range(1, count + 1):
            column = f"s{i:02d}"
            if column not in data.columns:
                continue
            value = pd.to_numeric(constellation[column], errors="coerce")
            if pd.notna(value):
                star_ids.append(int(value))

        visible_stars = [
            visible_by_hr[hr] for hr in star_ids if hr in visible_by_hr
        ]

        for first, second in zip(star_ids[:-1], star_ids[1:]):
            if first in visible_by_hr and second in visible_by_hr:
                a = visible_by_hr[first]
                b = visible_by_hr[second]
                lines.append({
                    "az1": float(a["Azimuth_deg"]),
                    "alt1": float(a["Altitude_deg"]),
                    "az2": float(b["Azimuth_deg"]),
                    "alt2": float(b["Altitude_deg"]),
                    "constellation": CONSTELLATION_NAMES.get(
                        abbreviation, abbreviation
                    )
                })

        if len(visible_stars) >= 2:
            # Average unit vectors so labels behave sensibly around north.
            az = np.radians([s["Azimuth_deg"] for s in visible_stars])
            mean_az = np.arctan2(np.sin(az).mean(), np.cos(az).mean())
            labels.append({
                "name": CONSTELLATION_NAMES.get(abbreviation, abbreviation),
                "azimuth": float(np.degrees(mean_az) % 360),
                "altitude": float(np.mean([s["Altitude_deg"] for s in visible_stars]))
            })

    return lines, labels


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/sky")
def sky():
    try:
        latitude = float(request.form["latitude"])
        longitude = float(request.form["longitude"])
        elevation = float(request.form.get("elevation", 0))
        date_time_utc = request.form["date_time_utc"].strip()

        if not -90 <= latitude <= 90:
            raise ValueError("Latitude must be between -90 and 90 degrees.")
        if not -180 <= longitude <= 180:
            raise ValueError("Longitude must be between -180 and 180 degrees.")

        stars_df = load_stars()
        stars = SkyCoord(
            ra=stars_df["RA_hours"].to_numpy() * u.hourangle,
            dec=stars_df["Dec_degrees"].to_numpy() * u.deg,
            frame=FK5(equinox=Time("J2000"))
        )

        location = EarthLocation(
            lat=latitude * u.deg,
            lon=longitude * u.deg,
            height=elevation * u.m
        )

        observation_time = Time(
            date_time_utc.replace(" ", "T"),
            format="isot",
            scale="utc"
        )

        frame = AltAz(
            obstime=observation_time,
            location=location,
            pressure=0 * u.hPa
        )
        local_sky = stars.transform_to(frame)

        stars_df["Altitude_deg"] = local_sky.alt.deg
        stars_df["Azimuth_deg"] = local_sky.az.deg
        visible = stars_df[stars_df["Altitude_deg"] > 0].copy()
        visible = visible.sort_values("Altitude_deg", ascending=False)

        output_columns = [
            "HR", "Name", "Visual_Magnitude", "Spectral_Type",
            "Altitude_deg", "Azimuth_deg"
        ]
        result_stars = []
        for _, star in visible.iterrows():
            magnitude = star["Visual_Magnitude"]
            result_stars.append({
                "hr": int(star["HR"]),
                "name": "" if pd.isna(star["Name"]) else str(star["Name"]),
                "magnitude": None if pd.isna(magnitude) else float(magnitude),
                "spectral_type": "" if pd.isna(star["Spectral_Type"]) else str(star["Spectral_Type"]),
                "altitude": float(star["Altitude_deg"]),
                "azimuth": float(star["Azimuth_deg"])
            })

        # Preserve the original project's visible_stars.csv output.
        visible[output_columns].to_csv(BASE_DIR / "visible_stars.csv", index=False)

        lines, labels = load_constellation_lines(visible)

        return jsonify({
            "success": True,
            "stars": result_stars,
            "lines": lines,
            "labels": labels,
            "count": len(result_stars),
            "latitude": latitude,
            "longitude": longitude,
            "elevation": elevation,
            "date_time_utc": date_time_utc
        })

    except Exception as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


if __name__ == "__main__":
    app.run(debug=True)
