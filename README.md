# Thailand Condominium Rental Price Analyzer

<img src="https://github.com/andrewliew86/thailand-condo-analyzer-streamlit-app/blob/main/images/IMG_4164.jpeg" width=60% height=60%>

Renting a condo is pretty common in Thailand. I was curious about prices of rentals in Bangkok while travelling there so I created a Streamlit web application for collecting and analyzing condo rental listings from [PropertyHub.in.th](https://propertyhub.in.th). This tool allows users to collect data on available condos in specific Bangkok areas, clean the data, and visualize key metrics such as rental prices, room sizes, and distributions.

## Features

- **Web Scraping**: Extracts condo listings including title, project, rental price, room size, unit type, and more.
- **Data Cleaning**: Processes raw scraped data into structured, analyzable format.
- **Visualization**: Interactive charts for price distributions, scatter plots, box plots, and bar charts.
- **Data Export**: Download filtered data as CSV.
- **Pre-scraped Data**: Includes sample scraped data for Phaya Thai and Sanam Pao areas.


Figure 1: Main UI of streamlit app

<img src="https://github.com/andrewliew86/thailand-condo-analyzer-streamlit-app/blob/main/images/dark_ui.PNG" width=70% height=70%>

Figure 2: Example analysis of rental data

<img src="https://github.com/andrewliew86/thailand-condo-analyzer-streamlit-app/blob/main/images/dark_analysis.PNG" width=70% height=70%>

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/thailand-property-scraper.git
   cd thailand-property-scraper
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

Run the Streamlit app:
```bash
streamlit run app.py
```

Navigate to the provided local URL in your browser. Select an area to scrape or load pre-existing data, apply filters, and explore the visualizations.

## Data

- Example scraped data is stored in the `data/` folder as CSV files.
- The app can scrape new data or load existing files for analysis.

## Disclaimer

This tool was built as a personal project and is not intended to be used for commercial purposes.
