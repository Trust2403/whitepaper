import os
import uuid
import matplotlib.pyplot as plt

OUTPUT_IMAGE_DIR = "generated_images"
os.makedirs(OUTPUT_IMAGE_DIR, exist_ok=True)

def generate_bar_chart(data: dict, title="Bar Chart", xlabel="X", ylabel="Y"):
    """
    Generate a bar chart from a dictionary of label:value pairs.
    """
    fig, ax = plt.subplots()
    labels = list(data.keys())
    values = list(data.values())

    ax.bar(labels, values, color='skyblue')
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.tick_params(axis='x', rotation=45)

    filename = f"bar_chart_{uuid.uuid4().hex[:8]}.png"
    path = os.path.join(OUTPUT_IMAGE_DIR, filename)
    plt.tight_layout()
    plt.savefig(path)
    plt.close()
    return path

def generate_pie_chart(data: dict, title="Pie Chart"):
    """
    Generate a pie chart from a dictionary of label:value pairs.
    """
    fig, ax = plt.subplots()
    labels = list(data.keys())
    values = list(data.values())

    ax.pie(values, labels=labels, autopct='%1.1f%%', startangle=140)
    ax.set_title(title)

    filename = f"pie_chart_{uuid.uuid4().hex[:8]}.png"
    path = os.path.join(OUTPUT_IMAGE_DIR, filename)
    plt.tight_layout()
    plt.savefig(path)
    plt.close()
    return path

def generate_line_chart(data: dict, title="Line Chart", xlabel="X", ylabel="Y"):
    """
    Generate a line chart from a dictionary of x:y values.
    """
    fig, ax = plt.subplots()
    x_vals = list(data.keys())
    y_vals = list(data.values())

    ax.plot(x_vals, y_vals, marker='o', linestyle='-', color='green')
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)

    filename = f"line_chart_{uuid.uuid4().hex[:8]}.png"
    path = os.path.join(OUTPUT_IMAGE_DIR, filename)
    plt.tight_layout()
    plt.savefig(path)
    plt.close()
    return path
