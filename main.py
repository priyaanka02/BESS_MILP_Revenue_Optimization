import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pyomo.environ import (
    ConcreteModel, Set, Param, Var, Binary,
    NonNegativeReals, Objective, Constraint,
    maximize, SolverFactory, value
)

# ── 1. LOAD DATA 
df = pd.read_csv(
    'data/day_ahead_prices.csv',
    sep=';',
    decimal='.',
    encoding='utf-8-sig'
)
df = df.iloc[:, [0, 2]].copy()
df.columns = ['timestamp', 'price_eur_mwh']
df['timestamp'] = pd.to_datetime(df['timestamp'])
df['price_eur_mwh'] = pd.to_numeric(df['price_eur_mwh'], errors='coerce')
df = df.dropna(subset=['price_eur_mwh'])
df = df.sort_values('timestamp').reset_index(drop=True)
df = df.head(168)

prices = {t: float(df['price_eur_mwh'].iloc[t]) for t in range(len(df))}
T_set = range(len(df))

print(f"Loaded {len(df)} hours of SMARD data")
print(f"Price range: {min(prices.values()):.1f} to {max(prices.values()):.1f} EUR/MWh")
print(f"Mean price: {sum(prices.values())/len(prices):.1f} EUR/MWh")

# ── 2. BATTERY PARAMETERS 
CAPACITY   = 60
P_MAX      = 30
EFF        = 0.90
SOC_MIN    = 6
SOC_MAX    = 54
SOC_INIT   = 30

# ── 3. BUILD PYOMO MODEL 
model = ConcreteModel(name="BESS_DayAhead_MILP")
model.T = Set(initialize=T_set)
model.price = Param(model.T, initialize=prices)
model.charge    = Var(model.T, within=NonNegativeReals, bounds=(0, P_MAX))
model.discharge = Var(model.T, within=NonNegativeReals, bounds=(0, P_MAX))
model.soc       = Var(model.T, within=NonNegativeReals, bounds=(SOC_MIN, SOC_MAX))
model.mode      = Var(model.T, within=Binary)

# ── 4. OBJECTIVE 
def objective_rule(m):
    return sum(
        m.price[t] * m.discharge[t] - m.price[t] * m.charge[t]
        for t in m.T
    )
model.objective = Objective(rule=objective_rule, sense=maximize)

# ── 5. CONSTRAINTS 
def soc_evolution(m, t):
    if t == 0:
        return m.soc[t] == SOC_INIT + EFF * m.charge[t] - m.discharge[t]
    else:
        return m.soc[t] == m.soc[t-1] + EFF * m.charge[t] - m.discharge[t]

model.soc_constraint  = Constraint(model.T, rule=soc_evolution)
model.charge_mode     = Constraint(model.T, rule=lambda m,t: m.charge[t]    <= P_MAX * (1 - m.mode[t]))
model.discharge_mode  = Constraint(model.T, rule=lambda m,t: m.discharge[t] <= P_MAX * m.mode[t])
model.end_constraint  = Constraint(rule=lambda m: m.soc[len(df)-1] >= SOC_INIT)

# ── 6. SOLVE 
from pyomo.contrib.appsi.solvers import Highs
solver = Highs()
result = solver.solve(model)

print(f"\nSolver status: {result.termination_condition}")


# ── 7. RESULTS 
charge_vals    = [value(model.charge[t])    for t in T_set]
discharge_vals = [value(model.discharge[t]) for t in T_set]
soc_vals       = [value(model.soc[t])       for t in T_set]

results = pd.DataFrame({
    'timestamp':  df['timestamp'],
    'price':      df['price_eur_mwh'].values,
    'charge':     charge_vals,
    'discharge':  discharge_vals,
    'soc':        soc_vals,
})

total_revenue = sum(
    results['price'].iloc[t] * discharge_vals[t] -
    results['price'].iloc[t] * charge_vals[t]
    for t in T_set
)

print(f"\nOptimal Revenue (7 days): €{total_revenue:,.2f}")
print(f"Hours charging:           {(results['charge'] > 0.1).sum()}")
print(f"Hours discharging:        {(results['discharge'] > 0.1).sum()}")
print(f"Avg buy price:   €{results[results['charge']>0.1]['price'].mean():.1f}/MWh")
print(f"Avg sell price:  €{results[results['discharge']>0.1]['price'].mean():.1f}/MWh")
print(f"Spread captured: €{results[results['discharge']>0.1]['price'].mean() - results[results['charge']>0.1]['price'].mean():.1f}/MWh")

# ── 8. VISUALIZE
fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(14, 10), sharex=True)
fig.suptitle(
    'BESS Day-Ahead Market Optimization — German Electricity Market\n'
    'Data source: SMARD.de (Bundesnetzagentur) | Model: MILP (Pyomo)',
    fontsize=12, fontweight='bold'
)

ax1.plot(results['timestamp'], results['price'], color='steelblue', linewidth=1.5, label='Day-ahead price')
ax1.axhline(results['price'].mean(), color='red', linestyle='--', alpha=0.6, label='Mean price')
ax1.set_ylabel('Price (€/MWh)')
ax1.set_title('EPEX Spot Day-Ahead Prices')
ax1.legend(fontsize=9)
ax1.grid(alpha=0.3)

ax2.bar(results['timestamp'], results['discharge'], width=0.03, color='green', alpha=0.8, label='Discharge (sell)')
ax2.bar(results['timestamp'], [-c for c in results['charge']], width=0.03, color='red', alpha=0.8, label='Charge (buy)')
ax2.set_ylabel('Power (MW)')
ax2.set_title('Optimal Charge / Discharge Schedule')
ax2.legend(fontsize=9)
ax2.grid(alpha=0.3)

ax3.fill_between(results['timestamp'], results['soc'], alpha=0.35, color='orange')
ax3.plot(results['timestamp'], results['soc'], color='darkorange', linewidth=1.5, label='State of charge')
ax3.axhline(SOC_MIN, color='red', linestyle='--', alpha=0.5, label=f'Min SOC ({SOC_MIN} MWh)')
ax3.axhline(SOC_MAX, color='green', linestyle='--', alpha=0.5, label=f'Max SOC ({SOC_MAX} MWh)')
ax3.set_ylabel('State of Charge (MWh)')
ax3.set_title('Battery State of Charge Over Time')
ax3.legend(fontsize=9)
ax3.grid(alpha=0.3)

ax3.xaxis.set_major_formatter(mdates.DateFormatter('%d.%m\n%H:%M'))
plt.xticks(rotation=0)
plt.tight_layout()
plt.savefig('bess_optimization_result.png', dpi=150, bbox_inches='tight')
plt.show()