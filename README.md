# BESS Day-Ahead Revenue Optimization (MILP)

A Mixed Integer Linear Programming (MILP) model that optimizes 
battery energy storage system (BESS) revenue on the German 
day-ahead electricity market.

## What it does
Given real hourly day-ahead electricity prices from the German 
market, the model decides the optimal charge/discharge schedule 
for a grid-scale battery to maximize revenue through price 
arbitrage — charging when electricity is cheap, discharging 
when it is expensive.

## Data
Real German day-ahead auction prices from **SMARD.de** 
(Bundesnetzagentur / EPEX Spot) — the official German 
electricity market data portal used by grid operators and 
energy traders.

Price range in sample data: -€80 to €245/MWh  
Optimization horizon: 168 hours (7 days)

## Battery Model
Realistic parameters matching grid-scale BESS project sizes:

| Parameter | Value |
|-----------|-------|
| Capacity | 60 MWh |
| Max charge/discharge power | 30 MW |
| Round-trip efficiency | 90% |
| Min state of charge | 6 MWh (10%) |
| Max state of charge | 54 MWh (90%) |
| Initial state of charge | 30 MWh (50%) |

## MILP Formulation
**Decision variables per hour:**
- Charge power (MW)
- Discharge power (MW)
- State of charge (MWh)
- Binary mode variable (1 = discharging, 0 = charging)

**Constraints:**
- Energy balance (state of charge evolution)
- Capacity bounds (min/max SOC)
- Power limits (max charge/discharge rate)
- No simultaneous charging and discharging (binary mode)
- End-state constraint (cycle fairness)

**Objective:** Maximize total revenue over the 7-day horizon

## Results
The model identifies low-price periods for charging and 
high-price periods for discharging, respecting all physical 
battery constraints simultaneously. Output includes:
- Optimal revenue (€)
- Hours spent charging vs discharging
- Average buy and sell prices
- Price spread captured
- Visualization of price curve, schedule, and state of charge

## Tech Stack
Python · Pyomo · HiGHS · pandas · matplotlib

## Data Source
[SMARD.de](https://www.smard.de) — Bundesnetzagentur  
Market: EPEX Spot Day-Ahead Auction  
Region: Germany/Luxembourg