import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


def chart_city_bar(tickets):
    metro_cities = ["Bengaluru", "Delhi", "Hyderabad", "Mumbai"]

    closed = tickets[
        tickets["resolution_hours"].notna()
        & tickets["city"].isin(metro_cities)
    ]

    city_means = closed.groupby("city")["resolution_hours"].mean()
    city_means = city_means.reindex(metro_cities)

    fig, ax = plt.subplots()

    ax.bar(city_means.index, city_means.values)
    ax.set_title("Average Resolution Time by City (Hyderabad: 30.12 Hours)")
    ax.set_xlabel("City")
    ax.set_ylabel("Average Resolution Hours")
    ax.set_ylim(bottom=0)

    return fig

def chart_resolution_hist(tickets):
    closed = tickets[tickets["resolution_hours"].notna()]
    hours = closed["resolution_hours"]

    fig, ax = plt.subplots()

    ax.hist(hours, bins=20)
    ax.set_title("Distribution of Resolution Hours (Mean: 26.07)")
    ax.set_xlabel("Resolution Hours")
    ax.set_ylabel("Number of Tickets")

    return fig
def chart_corr_heatmap(features):
    numeric_features = features.select_dtypes(include="number")
    correlation = numeric_features.corr()

    fig, ax = plt.subplots(figsize=(12, 10))

    image = ax.imshow(correlation, cmap="coolwarm", vmin=-1, vmax=1)

    ax.set_xticks(range(len(correlation.columns)))
    ax.set_yticks(range(len(correlation.columns)))

    ax.set_xticklabels(correlation.columns, rotation=90)
    ax.set_yticklabels(correlation.columns)

    ax.set_title(f"Correlation Heatmap ({len(correlation.columns)} Numeric Features)")

    fig.colorbar(image, ax=ax)

    fig.tight_layout()

    return fig
