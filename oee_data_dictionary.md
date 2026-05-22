# OEE Data Dictionary

**Schema:** 10 relational CSV tables exported from MES / CMMS / SCADA systems  
**VSMs:** Alpha, Beta, Gamma (3 independent production value streams)  
**Encoding:** UTF-8, decimal separator: period (.)  
**How to use:** Place your exported CSV files in `data/` following the schema below.

---

## Table Relationships

```
Calendario ────────────────────────────────┐
  Date + Shift                             │
                                           ▼
Maquinas ──────────────────────── Ordenes_Produccion ──── Hourly_Snapshots
  MachineID                         (fact — one row        (8 rows per order)
                                     per machine/shift)
Productos ─────────────────────────────────┘    │
  ProductID                                     │
                                                ├──── Paros_Eventos ──── Work_Orders
Catalogo_Paros ──────────────────────────────── ┘       │
  DowntimeTypeID                                        ├──── Operator_Notes
                                                        └──── SCADA_Signals
```

---

## 1. Calendario_OEE.csv
**Rows:** ~2,838 | **Granularity:** One row per date × shift

| Column | Type | Description | Valid Values |
|---|---|---|---|
| Date | date | Production date (YYYY-MM-DD) | 2022-01-01 to 2024-12-31 |
| Year | int | Calendar year | 2022, 2023, 2024 |
| Month | int | Calendar month | 1–12 |
| MonthName | str | Month name in English | January … December |
| Week | int | ISO week number | 1–53 |
| Day | int | Day of month | 1–31 |
| DayOfWeek | int | Day of week (1=Mon, 7=Sun) | 1–7 |
| DayName | str | Day name in English | Monday … Sunday |
| Shift | str | Shift name | Morning, Evening, Night |
| ShiftID | int | Shift identifier | 1=Morning, 2=Evening, 3=Night |
| ShiftStart | str | Shift start time (HH:MM) | 06:00, 14:00, 22:00 |
| ShiftEnd | str | Shift end time (HH:MM) | 14:00, 22:00, 06:00 |
| ShiftDuration_min | int | Net available minutes (after breaks) | 440 (Night), 450 (Morning/Evening) |

**Business rules:**
- Working days are Monday–Saturday; ~5% of Sundays are included (urgent production)
- Breaks: Morning 30 min, Evening 30 min, Night 40 min
- ShiftDuration_min = 480 − break_min

---

## 2. Maquinas_OEE.csv
**Rows:** 8 | **Granularity:** One row per machine

| Column | Type | Description | Valid Values |
|---|---|---|---|
| MachineID | str | Unique machine identifier | LINE_01 to LINE_08 |
| MachineName | str | Descriptive machine name | CNC-Alpha-1, Lathe-Beta-1, etc. |
| VSM | str | Value Stream the machine belongs to | Alpha, Beta, Gamma |
| Area | str | Manufacturing area | Machining |
| MachineType | str | Equipment type | CNC, Lathe, VMC |
| YearInstalled | int | Year machine was commissioned | 2011–2021 |
| DowntimeCostPerHr | int | Cost of unplanned downtime (USD/hr) | 360–420 |

**VSM profiles:**
| VSM | Lines | Profile | OEE Range |
|---|---|---|---|
| Alpha | LINE_01, LINE_02 | Highly automated, near-ideal cycle time, minimal losses | 78–92% |
| Beta | LINE_03, LINE_04, LINE_07 | Older fleet, chronic failures, longer cycle times | 52–75% |
| Gamma | LINE_05, LINE_06, LINE_08 | Mixed fleet, moderate automation | 65–85% |

---

## 3. Catalogo_Paros_OEE.csv
**Rows:** 12 | **Granularity:** Reference table — downtime type catalog

| Column | Type | Description | Valid Values |
|---|---|---|---|
| DowntimeTypeID | str | Unique downtime type code | NP01–NP08 (unplanned), P01–P04 (planned) |
| Category | str | Downtime category | Unplanned, Planned |
| TypeName | str | Descriptive name of the downtime type | See below |
| IsPlanned | bool | True if scheduled/preventive downtime | True, False |
| AvgDuration_min | int | Average event duration (minutes) | 12–180 |
| StdDev_min | int | Standard deviation of duration | 5–38 |

**Downtime types (sourced from VS_Health_Intelligence failure modes):**

| ID | Type | Category | Avg Duration |
|---|---|---|---|
| NP01 | Spindle Fault | Unplanned | 95 min |
| NP02 | Drive Fault | Unplanned | 80 min |
| NP03 | Tool Breakage | Unplanned | 25 min |
| NP04 | Coolant Leak | Unplanned | 40 min |
| NP05 | Axis Calibration Error | Unplanned | 55 min |
| NP06 | Material Shortage | Unplanned | 65 min |
| NP07 | Quality Hold | Unplanned | 45 min |
| NP08 | Minor Stop / Jam | Unplanned | 12 min |
| P01 | Scheduled Maintenance | Planned | 180 min |
| P02 | Product Changeover | Planned | 35 min |
| P03 | Safety / 5S Meeting | Planned | 20 min |
| P04 | Tooling Change (PM) | Planned | 45 min |

---

## 4. Productos_OEE.csv
**Rows:** 6 | **Granularity:** One row per part number

| Column | Type | Description | Valid Values |
|---|---|---|---|
| ProductID | str | Unique product identifier (= PartNumber) | PN-A001, PN-A002, PN-B001, PN-B002, PN-G001, PN-G002 |
| PartNumber | str | Engineering part number | Same as ProductID |
| ProductName | str | Descriptive part name | Heavy Bracket Alpha-A, etc. |
| VSM | str | Value Stream this product belongs to | Alpha, Beta, Gamma |
| Category | str | Product family | Alpha-Family, Beta-Family, Gamma-Family |
| IdealCycleTime_min | float | Theoretical minimum cycle time per unit (minutes) | 15.0–45.0 |
| ChangeoverTime_min | int | Average changeover time when switching to this product (minutes) | 15–45 |
| LaunchYear | int | Year product entered production | 2022 |

**Cycle times — why minutes, not seconds:**  
These are large machined components (heavy equipment, >50 kg). Cycle times range from 15 min (Bearing Block) to 45 min (Drive Shaft) due to multi-axis machining operations, fixturing, and quality inspection steps embedded in the cycle.

| Part Number | Description | Cycle Time | VSM |
|---|---|---|---|
| PN-A001 | Heavy Bracket Alpha-A | 20.0 min | Alpha |
| PN-A002 | Gear Housing Alpha-B | 22.0 min | Alpha |
| PN-B001 | Axle Carrier Beta-A | 38.0 min | Beta |
| PN-B002 | Drive Shaft Beta-B | 45.0 min | Beta |
| PN-G001 | Bearing Block Gamma-A | 15.0 min | Gamma |
| PN-G002 | Housing Plate Gamma-B | 18.0 min | Gamma |

---

## 5. Ordenes_Produccion_OEE.csv
**Rows:** ~22,704 | **Granularity:** One row per machine × shift × date  
**Primary key:** OrderID

| Column | Type | Description | Valid Values / Formula |
|---|---|---|---|
| OrderID | str | Unique 8-char order identifier (UUID-derived) | — |
| MachineID | str | Machine that ran this order | LINE_01 to LINE_08 |
| ProductID | str | Part number produced this shift | PN-A001 … PN-G002 |
| Date | date | Production date | 2022-01-01 to 2024-12-31 |
| Shift | str | Shift name | Morning, Evening, Night |
| OperatorID | str | Operator assigned to this shift | OP_001 to OP_030 |
| StartDateTime | datetime | Shift start timestamp | — |
| EndDateTime | datetime | Shift end timestamp | StartDateTime + 8h |
| PlannedTime_min | float | Available production minutes (after breaks) | 440–450 |
| PlannedDowntime_min | float | Planned stops (PM, changeover, safety) | 0–240 |
| UnplannedDowntime_min | float | Unplanned stops (failures, jams, holds) | 0–300 |
| OperatingTime_min | float | Actual running time | PlannedTime − PlannedDT − UnplannedDT |
| PlannedQty | int | Theoretical max units if running at ideal cycle time | PlannedTime / IdealCycleTime |
| ActualQty | int | Total units produced (good + scrap) | — |
| GoodQty | int | Units meeting quality spec | ActualQty − ScrapQty |
| ScrapQty | int | Rejected / reworked units | — |
| Availability | float | OEE Availability component | OperatingTime / PlannedTime ∈ [0,1] |
| Performance | float | OEE Performance component | (ActualQty × IdealCycleTime) / OperatingTime ∈ [0,1] |
| Quality | float | OEE Quality component | GoodQty / ActualQty ∈ [0,1] |
| OEE | float | Overall Equipment Effectiveness | Availability × Performance × Quality |
| MaintenanceFlag | bool | True if scheduled PM (P01) occurred this shift | True, False |

**OEE mathematical consistency:**  
`OEE = Availability × Performance × Quality` — enforced, tolerance < 0.001

**Patterns embedded:**
- +3% YoY improvement (2022→2023→2024)
- Night shift: Performance −4%, Quality −1.2%
- Monday Morning: Performance −6% (startup losses)
- August: −7% (vacation skeleton crew)
- December: −3% (year-end fatigue)
- 5 operators (OP_007, OP_013, OP_019, OP_024, OP_028) have +1.8% higher scrap rate

---

## 6. Paros_Eventos_OEE.csv
**Rows:** ~37,857 | **Granularity:** One row per downtime event  
**Primary key:** DowntimeEventID | **Foreign key:** OrderID → Ordenes_Produccion

| Column | Type | Description | Valid Values |
|---|---|---|---|
| DowntimeEventID | str | Unique 8-char event identifier | — |
| OrderID | str | Parent production order | — |
| MachineID | str | Machine affected | LINE_01 to LINE_08 |
| DowntimeTypeID | str | Type of stop (joins Catalogo_Paros) | NP01–NP08, P01–P04 |
| StartDateTime | datetime | Event start timestamp | Within order window |
| EndDateTime | datetime | Event end timestamp | ≥ StartDateTime |
| MinutesDown | float | Duration of stop in minutes | 5–480 |
| IsPlanned | bool | True if planned stop | True, False |
| OperatorID | str | Operator on shift | OP_001 to OP_030 |
| Responsable | str | Responsible department | Maintenance, Production |
| Comments | str | Logged event description | — |

**Relationship to Ordenes_Produccion:**  
`SUM(Paros_Eventos.MinutesDown WHERE IsPlanned=True) = Ordenes_Produccion.PlannedDowntime_min`  
`SUM(Paros_Eventos.MinutesDown WHERE IsPlanned=False) = Ordenes_Produccion.UnplannedDowntime_min`

---

## 7. Hourly_Snapshots_OEE.csv
**Rows:** ~181,632 | **Granularity:** 8 rows per order (one per hour within the shift)  
**Primary key:** SnapshotID | **Foreign key:** OrderID

| Column | Type | Description | Valid Values |
|---|---|---|---|
| SnapshotID | str | Unique snapshot identifier | — |
| OrderID | str | Parent production order | — |
| MachineID | str | Machine | LINE_01 to LINE_08 |
| Date | date | Production date | — |
| Shift | str | Shift | Morning, Evening, Night |
| Hour | int | Hour within the shift (1=first hour) | 1–8 |
| SnapshotTime | datetime | Timestamp of snapshot | StartDateTime + (Hour−1)×60 min |
| Cumulative_OEE | float | Cumulative OEE from shift start to this hour | 0–1 |
| Cumulative_GoodQty | int | Good units produced up to this hour | — |
| Cumulative_ScrapQty | int | Scrap units up to this hour | — |
| InstantPerformance | float | Instantaneous performance rate this hour | 0–1 |
| MicrostopCount | int | Number of micro-stops in this hour (Poisson λ=1.3) | 0–8 |

**Use case:** Feeds the intra-shift OEE trend chart and microstops bar chart in the operational dashboard.

---

## 8. SCADA_Signals_OEE.csv
**Rows:** ~22,704 | **Granularity:** One row per machine × shift (snapshot at shift start)  
**Primary key:** SignalID | **Foreign key:** OrderID

| Column | Type | Description | Units | Normal Range |
|---|---|---|---|---|
| SignalID | str | Unique signal record identifier | — | — |
| OrderID | str | Parent production order | — | — |
| MachineID | str | Machine | — | — |
| Date | date | Production date | — | — |
| Shift | str | Shift | — | — |
| SpindleSpeed_rpm | int | Main spindle rotational speed | RPM | 800–4,000 |
| FeedRate_mm_min | float | Programmed feed rate | mm/min | 80–500 |
| CuttingForce_N | float | Measured cutting force | N | 150–900 |
| Vibration_mm_s | float | Spindle vibration amplitude | mm/s | 0.3–7.0 |
| CoolantTemp_C | float | Coolant circuit temperature | °C | 15–40 |
| HydraulicPress_bar | float | Hydraulic system pressure | bar | 60–130 |
| AirPressure_bar | float | Pneumatic supply pressure | bar | 4.5–8.0 |
| PowerConsump_kW | float | Machine active power consumption | kW | 10–90 |

**Machine type baseline:**
- CNC machines: SpindleSpeed ~2,200 RPM baseline
- VMC (LINE_06): SpindleSpeed ~1,800 RPM baseline (larger tooling)

---

## 9. Operator_Notes_OEE.csv
**Rows:** ~31,012 | **Granularity:** 0–3 notes per shift  
**Primary key:** NoteID | **Foreign key:** OrderID

| Column | Type | Description | Valid Values |
|---|---|---|---|
| NoteID | str | Unique note identifier | — |
| OrderID | str | Parent production order | — |
| MachineID | str | Machine | LINE_01 to LINE_08 |
| Date | date | Production date | — |
| Shift | str | Shift | Morning, Evening, Night |
| OperatorID | str | Operator who logged the note | OP_001 to OP_030 |
| NoteTime | datetime | Timestamp when note was logged | Within shift window |
| NoteText | str | Free-text observation | 12 template categories |
| AudioDuration_sec | int | Duration of voice memo (if recorded) | 4–45, or NULL |

**Note frequency:**  
Shifts with downtime events generate at least 1 note. AudioDuration_sec is NULL for ~60% of notes (text-only entries).

---

## 10. Work_Orders_OEE.csv
**Rows:** ~5,856 | **Granularity:** One row per maintenance work order  
**Primary key:** WOID | **Foreign key:** DowntimeEventID → Paros_Eventos

| Column | Type | Description | Valid Values |
|---|---|---|---|
| WOID | str | Work order identifier (WO-XXXX format) | WO-XXXX |
| DowntimeEventID | str | Triggering downtime event | — |
| MachineID | str | Affected machine | LINE_01 to LINE_08 |
| OpenDate | datetime | Date/time WO was opened | — |
| CloseDate | datetime | Date/time WO was closed (NULL if open) | NULL if Status=Open |
| WOType | str | Type of maintenance action | Corrective, Condition-Based |
| Status | str | Current WO status | Closed (~75%), Open (~25%) |
| TechnicianID | str | Assigned technician | TECH-001 to TECH-010 |
| FailureModeID | str | Root failure type | NP01–NP08 |
| Description | str | Work order description | — |
| PartCost_USD | float | Spare parts cost | 50–1,800 |
| LaborHrs | float | Labor hours charged | 0.5–8.0 |

**Trigger criteria:** WOs are created for unplanned events with MinutesDown ≥ 60 minutes only.

---

## OEE Calculation Reference

```
Availability = OperatingTime_min / PlannedTime_min

Performance  = (ActualQty × IdealCycleTime_min) / OperatingTime_min

Quality      = GoodQty / ActualQty

OEE          = Availability × Performance × Quality
```

**World-class benchmark:** OEE ≥ 85%  
**Dataset baseline (2022):** ~70.9% | **Target trajectory:** +3% YoY → 75.2% by 2024

---

## Key Statistics (generated dataset)

| Metric | Value |
|---|---|
| Total production orders | 22,704 |
| Total downtime events | 37,857 |
| OEE mean (2022) | 70.9% |
| OEE mean (2023) | 73.0% |
| OEE mean (2024) | 75.2% |
| OEE mean (Morning) | 74.3% |
| OEE mean (Evening) | 73.4% |
| OEE mean (Night) | 71.5% |
| OEE minimum | 25.3% |
| OEE maximum | 100.0% |
| Hourly snapshots | 181,632 |
| SCADA signal records | 22,704 |
| Operator notes | 31,012 |
| Maintenance work orders | 5,856 |
