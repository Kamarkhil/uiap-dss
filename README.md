# University Intelligent Academic Planning and Decision Support System

## UIAP-DSS

**University:** Afghan International Islamic University  
**Faculty:** Computer Science  
**Department:** Artificial Intelligence  
**Course:** AI Techniques  
**Lecturer:** Assistant Professor Dr. Rohani Rohan  
**Group:** Group 1

## Project Overview

The University Intelligent Academic Planning and Decision Support System is an integrated AI application consisting of two cooperating intelligent agents and ten interconnected AI modules.

## Group 1 Responsibilities

- Goal-based intelligent agent controller
- Request validation and task identification
- Agent state management
- Dynamic module dispatch
- Multi-step workflow coordination
- Execution tracing and error handling
- System integration

## Technologies

- Python 3.11+
- JSON
- Pytest
- Git

## Installation

Create and activate a Python virtual environment, then install the required dependencies using:

`python -m pip install -r requirements.txt`

## Running the Application

`python main.py`

## Running Tests

`python -m pytest -v`

## Group 1 Development Status

The Group 1 controller validates shared request contracts, checks task-specific prerequisites, selects modules from a task registry, and preserves execution status and traces. It lazily loads module `run()` functions so modules can be integrated independently.

The `schedule_class` workflow coordinates Groups 4, 3, and 10. Until those groups provide their implementations, `config.json` enables visibly labelled mocks; mock responses do not claim to contain algorithm results. Set `use_mock_modules` to `false` to report unavailable modules instead of using mocks.

Run the Group 1 tests with:

`python -m pytest -v tests/test_group01.py tests/test_contracts.py`
