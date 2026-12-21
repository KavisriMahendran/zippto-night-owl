"""Run everything: python src/pipeline.py"""
import data_cleaning, analytics, experiment, report

def run():
    data_cleaning.run(); analytics.build_db(); analytics.answers(); experiment.run(); report.run()

if __name__ == "__main__":
    run()
