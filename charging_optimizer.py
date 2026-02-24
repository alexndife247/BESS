import logging
import streamlit as st
import pyomo.environ as pyo
from config.config import CHARGING_PARAMS, solver_directory_path
import os
import re
from datetime import datetime

logger = logging.getLogger(__name__)


class ChargingOptimizer:
    def __init__(self):
        self.efficiency = CHARGING_PARAMS['battery_efficiency']
        self.performance_fee = CHARGING_PARAMS['performance_fee']
        self.variable_fee = CHARGING_PARAMS['variable_fee']
        self.tax_fee = CHARGING_PARAMS['tax_fee']
        self.min_power = CHARGING_PARAMS['min_power']
        self.big_m = CHARGING_PARAMS['big_m']
        self.solver_directory_path = solver_directory_path

    def optimize_immediate_charging(self, user_inputs, DA_prices, CO2_emissions):
        """Optimize immediate charging profile"""
        required_energy = user_inputs["energy"]
        max_power = 3 * CHARGING_PARAMS['voltage'] * user_inputs["Imax"] / 1000  # [kW]
        request_time = datetime.strptime(user_inputs["request_time"], '%Y-%m-%d %H:%M:%S')

        time_slots = []
        if request_time.minute == 0:
            time_slots = [1] * user_inputs["duration"]
        else:
            time_slots.append((60 - request_time.minute) / 60)
            time_slots.extend([1] * (user_inputs["duration"] - 1))
            time_slots.append(request_time.minute / 60)

        # Model
        model = pyo.ConcreteModel()
        model.T = pyo.Set(initialize=range(len(time_slots)))
        model.power = pyo.Var(model.T, within=pyo.NonNegativeReals, bounds=(0, max_power))
        model.u = pyo.Var(model.T, within=pyo.Binary)

        # Objective: Minimize cost
        def obj_rule(model):
            return sum(self.variable_fee * model.power[t] * t for t in model.T)

        model.objective = pyo.Objective(rule=obj_rule, sense=pyo.minimize)

        # Energy constraint
        def energy_rule(model):
            return sum(self.efficiency * model.power[t] * time_slots[t] for t in model.T) >= required_energy

        model.energy_constraint = pyo.Constraint(rule=energy_rule)

        # Power constraints
        def power_rule1(model, t):
            return model.power[t] >= self.min_power * model.u[t]

        model.power_constraint1 = pyo.Constraint(model.T, rule=power_rule1)

        def power_rule2(model, t):
            return model.power[t] <= self.big_m * model.u[t]

        model.power_constraint2 = pyo.Constraint(model.T, rule=power_rule2)

        try:
            solver = pyo.SolverFactory('glpk', executable=self.solver_directory_path + '\\glpk-4.65\\w64\\glpsol.exe')
            results = solver.solve(model)
            if results.solver.status == pyo.SolverStatus.ok:
                total_cost = (self.performance_fee * max(pyo.value(model.power[:])) * 1 + sum(
                    (self.variable_fee + self.tax_fee + DA_prices[t]) * time_slots[t] * pyo.value(
                        model.power[t]) for t in model.T))
                total_emission = (sum(CO2_emissions[t] * time_slots[t] * pyo.value(model.power[t]) for t in model.T))
                return [[pyo.value(model.power[t]) for t in model.T], [time_slots[t] for t in model.T],
                        total_cost, total_emission]
            else:
                raise Exception("Optimization failed to find a solution")

        except Exception as e:
            logger.error(f"Immediate charging optimization failed: {str(e)}")
            raise

    def optimize_cost(self, user_inputs, DA_prices, CO2_emissions):
        charging_method = user_inputs["charging_method"]
        required_energy = user_inputs["energy"]
        max_power = 3 * CHARGING_PARAMS['voltage'] * user_inputs["Imax"] / 1000  # [kW]
        request_time = datetime.strptime(user_inputs["request_time"], '%Y-%m-%d %H:%M:%S')

        time_slots = []
        if request_time.minute == 0:
            time_slots = [1] * user_inputs["duration"]
        else:
            time_slots.append((60 - request_time.minute) / 60)
            time_slots.extend([1] * (user_inputs["duration"] - 1))
            time_slots.append(request_time.minute / 60)

        """Optimize charging profile for minimum cost"""
        # Model
        model = pyo.ConcreteModel()
        model.T = pyo.Set(initialize=range(len(time_slots)))
        if charging_method == "Unidirectional":
            model.power = pyo.Var(model.T, within=pyo.NonNegativeReals, bounds=(0, max_power))
            model.u = pyo.Var(model.T, within=pyo.Binary)
        else:
            model.power = pyo.Var(model.T, within=pyo.Reals, bounds=(-max_power, max_power))
            model.cha_power = pyo.Var(model.T, within=pyo.Reals, bounds=(0, max_power))
            model.dis_power = pyo.Var(model.T, within=pyo.Reals, bounds=(0, max_power))
            model.u_dis = pyo.Var(model.T, within=pyo.Binary)
            model.u_cha = pyo.Var(model.T, within=pyo.Binary)
        model.peakload = pyo.Var(within=pyo.NonNegativeReals, initialize=0)

        # Objective: Minimize cost
        def obj_rule(model):
            return sum((self.variable_fee + self.tax_fee + DA_prices[t]) * time_slots[t] * model.power[t]
                       for t in model.T) + model.peakload * self.performance_fee * 1

        model.objective = pyo.Objective(rule=obj_rule, sense=pyo.minimize)

        # Energy constraint
        def energy_rule(model):
            return sum(self.efficiency * model.power[t] * time_slots[t] for t in model.T) >= required_energy

        model.energy_constraint = pyo.Constraint(rule=energy_rule)

        # Power constraints
        if charging_method == "Unidirectional":
            def power_rule1(model, t):
                return model.power[t] >= self.min_power * model.u[t]

            model.power_constraint1 = pyo.Constraint(model.T, rule=power_rule1)

            def power_rule2(model, t):
                return model.power[t] <= self.big_m * model.u[t]

            model.power_constraint2 = pyo.Constraint(model.T, rule=power_rule2)
        else:
            def power_rule1(model, t):
                return model.power[t] == model.cha_power[t] - model.dis_power[t]

            model.power_constraint1 = pyo.Constraint(model.T, rule=power_rule1)

            def power_rule2(model, t):
                return model.cha_power[t] >= self.min_power * model.u_cha[t]

            model.power_constraint2 = pyo.Constraint(model.T, rule=power_rule2)

            def power_rule3(model, t):
                return model.cha_power[t] <= self.big_m * model.u_cha[t]

            model.power_constraint3 = pyo.Constraint(model.T, rule=power_rule3)

            def power_rule4(model, t):
                return model.dis_power[t] >= self.min_power * model.u_dis[t]

            model.power_constraint4 = pyo.Constraint(model.T, rule=power_rule4)

            def power_rule5(model, t):
                return model.dis_power[t] <= self.big_m * model.u_dis[t]

            model.power_constraint5 = pyo.Constraint(model.T, rule=power_rule5)

            def power_rule6(model, t):
                return model.u_dis[t] + model.u_cha[t] <= 1

            model.power_constraint6 = pyo.Constraint(model.T, rule=power_rule6)

        # Peak load constraint
        def peakload_rule(model, t):
            return model.peakload >= model.power[t]

        model.peakload_constraint = pyo.Constraint(model.T, rule=peakload_rule)

        try:
            solver = pyo.SolverFactory('glpk', executable=self.solver_directory_path + '\\glpk-4.65\\w64\\glpsol.exe')
            results = solver.solve(model)

            if results.solver.status == pyo.SolverStatus.ok:
                total_cost = (self.performance_fee * max(pyo.value(model.power[:])) * 1 + sum(
                    (self.variable_fee + self.tax_fee + DA_prices[t]) * time_slots[t] * pyo.value(
                        model.power[t]) for t in model.T))
                total_emission = (sum(CO2_emissions[t] * time_slots[t] * pyo.value(model.power[t]) for t in model.T))
                return [[pyo.value(model.power[t]) for t in model.T], [time_slots[t] for t in model.T],
                        total_cost, total_emission]
            else:
                raise Exception("Optimization failed to find a solution")

        except Exception as e:
            logger.error(f"Cost minimizing charging optimization failed: {str(e)}")
            raise

    def optimize_emissions(self, user_inputs, DA_prices, CO2_emissions):
        required_energy = user_inputs["energy"]
        max_power = 3 * CHARGING_PARAMS['voltage'] * user_inputs["Imax"] / 1000  # [kW]
        request_time = datetime.strptime(user_inputs["request_time"], '%Y-%m-%d %H:%M:%S')

        time_slots = []
        if request_time.minute == 0:
            time_slots = [1] * user_inputs["duration"]
        else:
            time_slots.append((60 - request_time.minute) / 60)
            time_slots.extend([1] * (user_inputs["duration"] - 1))
            time_slots.append(request_time.minute / 60)

        """Optimize charging profile for minimum emissions"""
        # get glpk solver path
        filename = 'glpk-4.65'
        file_path = os.path.join(os.getcwd(), filename)
        directory_path = os.path.dirname(file_path)

        # Model
        model = pyo.ConcreteModel()
        model.T = pyo.Set(initialize=range(len(time_slots)))
        model.power = pyo.Var(model.T, within=pyo.NonNegativeReals, bounds=(0, max_power))
        model.u = pyo.Var(model.T, within=pyo.Binary)

        # Objective: Minimize cost
        def obj_rule(model):
            return sum(CO2_emissions[t] * model.power[t] * time_slots[t] for t in model.T)

        model.objective = pyo.Objective(rule=obj_rule, sense=pyo.minimize)

        # Energy constraint
        def energy_rule(model):
            return sum(self.efficiency * model.power[t] * time_slots[t] for t in model.T) >= required_energy

        model.energy_constraint = pyo.Constraint(rule=energy_rule)

        # Power constraints
        def power_rule1(model, t):
            return model.power[t] >= self.min_power * model.u[t]

        model.power_constraint1 = pyo.Constraint(model.T, rule=power_rule1)

        def power_rule2(model, t):
            return model.power[t] <= self.big_m * model.u[t]

        model.power_constraint2 = pyo.Constraint(model.T, rule=power_rule2)

        try:
            solver = pyo.SolverFactory('glpk', executable=self.solver_directory_path + '\\glpk-4.65\\w64\\glpsol.exe')
            results = solver.solve(model)

            if results.solver.status == pyo.SolverStatus.ok:
                total_cost = (self.performance_fee * max(pyo.value(model.power[:])) * 1 + sum(
                    (self.variable_fee + self.tax_fee + DA_prices[t]) * time_slots[t] * pyo.value(
                        model.power[t]) for t in model.T))
                total_emission = (sum(CO2_emissions[t] * time_slots[t] * pyo.value(model.power[t]) for t in model.T))
                return [[pyo.value(model.power[t]) for t in model.T], [time_slots[t] for t in model.T],
                        total_cost, total_emission]
            else:
                raise Exception("Optimization failed to find a solution")

        except Exception as e:
            logger.error(f"CO2 minimizing charging optimization failed: {str(e)}")
            raise

