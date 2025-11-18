import streamlit as st
import xml.etree.ElementTree as ET
import pandas as pd
from collections import defaultdict

st.set_page_config(page_title="CVAT Project Clearly_visible Checker", layout="wide")

st.title("CVAT Project – 'Clearly_visible' Coverage Checker")

st.write(
    """
Upload one or more **CVAT project XML files** (video export with multiple tasks).

For each **task** in the project, the app will:

- Count all annotations (boxes / polygons / etc.) on its tracks  
- Count how many have `attribute name="Clearly_visible"` = **True**  
- Calculate the percentage of `Clearly_visible=True`  
- Mark **Pass** if ≥ 20%, otherwise **Fail**

Result is one row **per task**.
"""
)

# Which shape tags to consider as annotations
SHAPE_TAGS = ["box", "polygon", "polyline", "points", "mask", "ellipse", "cuboid"]


def parse_cvat_project_xml(file_bytes: bytes, fallback_name: str):
    """
    Parse a CVAT project XML file and return a list of dicts,
    one per task in the project.

    Each dict:
      - task_id
      - task_name
      - total_annotations
      - clearly_visible_true
      - clearly_visible_true_percent
      - pass_fail
    """
    root = ET.fromstring(file_bytes)

    # ---------- 1. Read task metadata from <meta><project><tasks> ----------
    tasks_meta = {}  # task_id -> task_name

    for t in root.findall(".//meta/project/tasks/task"):
        tid = (t.findtext("id") or "").strip()
        name = (t.findtext("name") or "").strip()
        if tid:
            tasks_meta[tid] = name

    # ---------- 2. Count annotations per task via <track task_id="..."> ----------
    counts = defaultdict(lambda: {"total": 0, "visible_true": 0})

    # Iterate over all tracks
    for track in root.findall(".//track"):
        task_id = (track.get("task_id") or "").strip()
        if not task_id:
            # If no task_id, you can choose to skip or group under "unknown"
            task_id = "unknown"

        # For each shape tag inside the track
        for tag in SHAPE_TAGS:
            for shape in track.findall(tag):
                counts[task_id]["total"] += 1

                # Check attributes under this shape
                visible_true = False
                for attr in shape.findall("attribute"):
                    if attr.get("name") == "Clearly_visible":
                        value = (attr.text or "").strip().lower()
                        if value == "true":
                            visible_true = True
                        break

                if visible_true:
                    counts[task_id]["visible_true"] += 1

    # ---------- 3. Build rows per task ----------
    rows = []

    # Union of tasks that exist in meta and/or in counts
    all_task_ids = set(tasks_meta.keys()) | set(counts.keys())

    for tid in sorted(all_task_ids, key=lambda x: (x == "unknown", x)):
        total = counts[tid]["total"] if tid in counts else 0
        visible_true = counts[tid]["visible_true"] if tid in counts else 0

        if total > 0:
            percent = (visible_true / total) * 100.0
        else:
            percent = 0.0

        pass_fail = "Pass" if percent >= 20.0 else "Fail"

        task_name = tasks_meta.get(tid, f"{fallback_name} [task {tid}]")

        rows.append(
            {
                "task_id": tid,
                "task_name": task_name,
                "total_annotations": total,
                "clearly_visible_true": visible_true,
                "clearly_visible_true_percent": round(percent, 2),
                "pass_fail": pass_fail,
            }
        )

    return rows


uploaded_files = st.file_uploader(
    "Upload CVAT project XML file(s)",
    type=["xml"],
    accept_multiple_files=True,
)

if uploaded_files:
    all_results = []

    for uploaded in uploaded_files:
        try:
            rows = parse_cvat_project_xml(
                uploaded.getvalue(), fallback_name=uploaded.name
            )
            all_results.extend(rows)
        except Exception as e:
            st.error(f"Failed to parse `{uploaded.name}`: {e}")

    if all_results:
        df = pd.DataFrame(all_results)

        st.subheader("Summary per Task")
        st.dataframe(df, use_container_width=True)

        csv_data = df.to_csv(index=False).encode("utf-8")

        st.download_button(
            label="Download CSV",
            data=csv_data,
            file_name="cvat_project_clearly_visible_summary.csv",
            mime="text/csv",
        )
    else:
        st.warning("No valid project XML files were processed.")
else:
    st.info("Upload one or more CVAT project XML files to begin.")
