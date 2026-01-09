# Sumo Tournament Tracker

A single-page static web application that visualizes how each rikishi's (sumo wrestler's) record evolves over the 15 days of a honbasho (Grand Sumo tournament).

## Features

- **Two Visualization Views:**
  - **Progress over Time**: Shows cumulative wins vs tournament day with line charts
  - **Record Space**: Shows wins vs losses positioning for any given day

- **Interactive Elements:**
  - Day slider to navigate through the tournament
  - Clickable wrestler avatars showing bout details
  - Play/pause animation to watch tournament progression
  - Filter wrestlers by rank (All, Yokozuna, Ozeki+, Sanyaku+)
  - **Hover cards**: Hover over any wrestler portrait to see detailed stats including:
    - Current record and win percentage
    - Games above/below .500
    - Current streak (win/loss)
    - Kachi-koshi (winning record) status
    - Heya (stable) affiliation
  - **Position fan display**: Hover over standings positions with multiple wrestlers to see all wrestlers at that record fanned out vertically
  - **YouTube Mode toggle**: Shifts standings by 1 day for viewers watching YouTube broadcasts (posted the next day American time during the work week)

- **Wrestler Portraits:**
  - Official portraits fetched from the NSK (Nihon Sumo Kyokai) website
  - Stored locally for fast loading and offline use
  - Run `python fetch_images.py` to download current portraits

- **Responsive Design:**
  - Mobile-friendly layout
  - Adapts to different screen sizes

## Live Data Source

This application uses the [Sumo API](https://sumo-api.com) to fetch real-time tournament data including:
- Tournament roster (banzuke)
- Daily bout results (torikumi)
- Wrestler information

## Setup & Installation

### Prerequisites
- A modern web browser (Chrome, Firefox, Safari, Edge)
- A local web server (for CORS compliance)

### Quick Start

1. **Clone or download this repository**

2. **Set up Python environment and fetch wrestler images**
   ```bash
   # Create virtual environment (if not already created)
   python -m venv .venv
   
   # Activate the virtual environment
   # Windows:
   .venv\Scripts\activate
   # Mac/Linux:
   source .venv/bin/activate
   
   # Install dependencies
   pip install httpx
   
   # Fetch wrestler portraits from the official NSK website
   python fetch_images.py
   ```
   
   This downloads official portraits from the Nihon Sumo Kyokai website and saves them locally in `img/rikishi/`. The script also creates a mapping file (`data/rikishiImages.json`) that links wrestler IDs to their local image paths.

3. **Update tournament configuration** (optional)
   - Edit `config.json` to change the tournament:
   ```json
   {
     "currentBashoId": "202511",
     "division": "makuuchi",
     "bashoName": "Kyushu Basho 2025"
   }
   ```
   
   Basho ID format: `YYYYMM` where MM is the tournament month:
   - 01 = Hatsu Basho (January, Tokyo)
   - 03 = Haru Basho (March, Osaka)
   - 05 = Natsu Basho (May, Tokyo)
   - 07 = Nagoya Basho (July, Nagoya)
   - 09 = Aki Basho (September, Tokyo)
   - 11 = Kyushu Basho (November, Fukuoka)

4. **Serve the files using a local web server**

   Choose one of these options:

   **Option A: Python (if installed)**
   ```bash
   # Python 3
   python -m http.server 8000
   
   # Python 2
   python -m SimpleHTTPServer 8000
   ```

   **Option B: Node.js (if installed)**
   ```bash
   npx serve
   ```

   **Option C: VS Code Live Server**
   - Install the "Live Server" extension
   - Right-click on `index.html` and select "Open with Live Server"

   **Option D: PowerShell (Windows)**
   ```powershell
   # Start a simple HTTP server on port 8000
   Start-Process "http://localhost:8000"
   python -m http.server 8000
   ```

5. **Open in browser**
   - Navigate to `http://localhost:8000` (or the port your server uses)

## Adding Wrestler Photos

To display wrestler photos instead of initials:

1. **Obtain wrestler images** (80x80 to 100x100px recommended)
   - Download from official sources with proper attribution
   - Name files with the rikishi ID (e.g., `rikishiId_123.jpg`)
   - Place in `img/rikishi/` directory

2. **Update the image mapping**
   - Edit `data/rikishiImages.json`:
   ```json
   {
     "rikishiId_123": "img/rikishi/rikishiId_123.jpg",
     "rikishiId_456": "img/rikishi/rikishiId_456.jpg"
   }
   ```

3. **Important**: Respect copyright and licensing
   - Use only images you have rights to
   - Credit sources appropriately
   - Consider using official press photos or creating simple avatars

## Project Structure

```
sumo/
├── index.html              # Main HTML page
├── styles.css              # Styling and responsive design
├── main.js                 # Application logic and D3.js visualization
├── config.json             # Tournament configuration
├── agent.txt               # Project specification document
├── README.md               # This file
├── data/
│   └── rikishiImages.json  # Wrestler image mappings
└── img/
    └── rikishi/            # Wrestler photos directory
```

## Usage

1. **Select a view** using the dropdown:
   - Progress over Time: See how wins accumulate
   - Record Space: See win-loss distribution

2. **Navigate days** using the slider or play button

3. **Filter wrestlers** by rank to focus on top competitors

4. **Click wrestler avatars** to see detailed bout information

5. **Hover over lines or avatars** for quick wrestler info

## Technology Stack

- **HTML5/CSS3**: Page structure and styling
- **Vanilla JavaScript**: Application logic
- **D3.js v7**: Data visualization and SVG manipulation
- **Sumo API**: Live tournament data

## Browser Compatibility

- Chrome 90+
- Firefox 88+
- Safari 14+
- Edge 90+

## Hosting Options

This is a static site that can be hosted on:
- GitHub Pages
- Netlify
- Vercel
- Any static hosting service

To deploy:
1. Push files to a Git repository
2. Connect to your hosting service
3. Deploy from the repository root

## Data Considerations

- **CORS**: The Sumo API supports CORS for client-side requests
- **Rate Limits**: Be mindful of API rate limits
- **Cache**: Data is fetched on page load; refresh to update
- **Tournament Progress**: The app automatically detects the current tournament day

## Troubleshooting

**Images not loading?**
- Check that image paths in `rikishiImages.json` are correct
- Verify files exist in `img/rikishi/` directory
- Check browser console for 404 errors

**API errors?**
- Verify the Sumo API is accessible
- Check that `currentBashoId` in `config.json` is valid
- Ensure you have an internet connection

**Page not loading locally?**
- Must use a web server (not `file://` protocol)
- Check for CORS errors in browser console

## Credits

- **Data**: [Sumo API](https://sumo-api.com)
- **Official Results**: [Nihon Sumo Kyokai](https://www.sumo.or.jp/EnHonbashoMain/)
- **Visualization**: D3.js library

## License

This project is for educational and informational purposes. Respect copyright and terms of use for all data sources and images.

## Future Enhancements

Potential features to add:
- Toggle between multiple basho (tournament selector)
- Yusho race highlighting (championship contenders)
- Per-wrestler sparkline charts
- Export/share functionality
- Dark mode
- Additional statistics and analytics

## Contributing

Feel free to fork this project and submit pull requests for improvements!
