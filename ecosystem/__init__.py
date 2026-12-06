# -*- coding: utf-8 -*-
"""ECO WORLD 生态模拟包。"""
from .environment import Environment, GRASS, WATER, ROCK
from .animals import Rabbit, Fox
from .simulation import Simulation

__all__ = ["Environment", "Rabbit", "Fox", "Simulation", "GRASS", "WATER", "ROCK"]