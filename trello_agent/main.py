"""
Main entry point — runs the worker agent then the fact check agent.
"""

import agent as worker
import fact_check_agent as fact_checker


def main():
    print("=== Worker Agent ===")
    worker.run()

    print("\n=== Fact Check Agent ===")
    fact_checker.run()


if __name__ == "__main__":
    main()
