# make robot  -> compile le robot simulé
# make test   -> lance les tests
robot: robot/robot_sim

robot/robot_sim: robot/robot_sim.cpp
	c++ -std=c++17 -O2 -Wall -pthread robot/robot_sim.cpp -o robot/robot_sim

test: robot
	uv run pytest -q
