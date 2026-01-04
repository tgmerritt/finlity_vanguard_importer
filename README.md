<p align="center">
  <img src="images/finlity-logo-medium.png" alt="Finlity Logo" width="200" height="200">
</p>

<h1 align="center">Vanguard CSV Importer</h1>

<p align="center">
  <strong>A community plugin for <a href="https://github.com/tgmerritt/investment_dashboard">Finlity</a></strong>
</p>

<p align="center">
  <a href="#installation">Installation</a> •
  <a href="#usage">Usage</a> •
  <a href="#supported-formats">Supported Formats</a> •
  <a href="#contributing">Contributing</a>
</p>

---

## Overview

This plugin adds support for importing portfolio positions from **Vanguard CSV exports** into Finlity. It automatically detects and parses Vanguard's export format, extracting your positions, share counts, prices, and cost basis information.

## Features

- Automatic detection of Vanguard CSV files
- Support for both mutual funds and ETFs
- Extracts account names from export files
- Handles various Vanguard export formats
- Parses cost basis and average cost data
- Recognizes common Vanguard fund symbols (VFIAX, VTSAX, VTI, VOO, etc.)

## Installation

### Option 1: Install via Finlity UI (Recommended)

1. Open Finlity in your browser
2. Navigate to **Settings** > **Plugins**
3. Click **Install from GitHub**
4. Enter the repository URL: `https://github.com/tgmerritt/finlity_vanguard_importer`
5. Click **Install**

### Option 2: Manual Installation

1. Clone this repository:
   ```bash
   git clone https://github.com/tgmerritt/finlity_vanguard_importer.git
   ```

2. Copy the plugin to your Finlity plugins directory:
   ```bash
   cp -r finlity_vanguard_importer /path/to/finlity/src/plugins/installed/vanguard-csv/
   ```

3. Restart Finlity or trigger plugin discovery via the API:
   ```bash
   curl -X POST http://localhost:8000/api/plugins/discover
   ```

4. Enable the plugin in Finlity's Settings > Plugins page.

## Usage

### Exporting from Vanguard

1. Log in to your Vanguard account at [vanguard.com](https://vanguard.com)
2. Navigate to your **Portfolio** or **Holdings** page
3. Look for a **Download** or **Export** option
4. Select **CSV** format
5. Save the file to your computer

### Importing into Finlity

1. In Finlity, go to **Import** or drag and drop your CSV file
2. Select the appropriate account type (e.g., "Roth IRA", "Taxable")
3. The plugin will automatically detect the Vanguard format
4. Review the imported positions
5. Confirm the import

## Supported Formats

This plugin supports CSV exports from:

- Vanguard Personal Investor accounts
- Vanguard Brokerage accounts
- Vanguard 401(k) exports (when available in CSV)
- Vanguard IRA exports

### Expected Columns

The plugin recognizes these column names (case-insensitive):

| Column Type | Recognized Names |
|-------------|-----------------|
| Symbol | Symbol, Ticker, Ticker Symbol |
| Name | Investment Name, Fund Name, Description, Security Description |
| Shares | Shares, Quantity, Units, Share Balance |
| Price | Share Price, Price, Current Price, NAV |
| Value | Total Value, Current Value, Market Value |
| Cost Basis | Cost Basis, Total Cost Basis, Original Cost |

## Creating Your Own Plugin

This plugin serves as a reference implementation for creating Finlity importer plugins. To create your own:

1. **Fork this repository** as a starting point
2. **Modify `plugin.yaml`** with your plugin's metadata
3. **Update `importer.py`** to handle your brokerage's export format
4. **Test** with sample export files
5. **Publish** to GitHub and share with the community!

### Plugin Structure

```
your-plugin/
├── plugin.yaml       # Plugin metadata and configuration
├── importer.py       # Main plugin implementation
├── __init__.py       # Package marker
├── README.md         # Documentation
└── LICENSE           # License file
```

### Key Methods to Implement

```python
class YourImporter(ImporterPlugin):
    def can_handle(self, file_path: Path, content_preview: bytes) -> float:
        """Return confidence score 0.0-1.0 for handling this file."""
        pass

    def import_file(self, file_path: Path, account_type: str) -> ImportResult:
        """Parse the file and return positions."""
        pass
```

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Author

**Tyler Merritt** - [tgmerritt@gmail.com](mailto:tgmerritt@gmail.com)

---

<p align="center">
  Made with care for the <a href="https://github.com/tgmerritt/investment_dashboard">Finlity</a> community
</p>
