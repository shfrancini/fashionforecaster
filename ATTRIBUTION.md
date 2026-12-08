# Attribution

ChatGPT/Codex generated and revised the Python and browser implementation, automated tests, documentation, and interface design under Scarlett Francini’s direction. File-level comments identify AI-assisted code. Forecasts and statistics are calculated from the included data; Qwen3 explanations use prompting without fine-tuning. The presentation logo was created with OpenAI image generation.

## Data

- **Google Trends:** US fashion searches from [mtsdrury/fashion-demand-forecast](https://github.com/mtsdrury/fashion-demand-forecast), Catherine Dube’s [Hemline Theory project](https://github.com/cdube89128/DATA-607), and the supplied skinny-jeans export. Publisher revisions, URLs, and hashes are in `data/processed/unified/catalog.json`. [Google Trends attribution and use](https://support.google.com/trends/answer/4365538).
- **StreetStyle-27K:** Matzen, Bala, and Snavely, *StreetStyle: Exploring world-wide clothing styles from millions of photos* (2017), [research page](http://streetstyle.cs.cornell.edu/). US aggregates use the [Washington University annotation mirror](https://csex57.github.io/f2019/clothing/raw_data/final_city_info.json). Original annotation provenance is inherited; source photographs are not redistributed.
- **GeoStyle:** Mall et al., *GeoStyle: Discovering Fashion Trends and Events* (ICCV 2019), [research and data](https://geostyle.cs.cornell.edu/). Barcelona attribute metadata, CC BY 4.0. Source photographs are not redistributed.
- **Economic indicators:** US unemployment and CPI from the Bureau of Labor Statistics through [FRED](https://fred.stlouisfed.org/); Spain unemployment from OECD/FRED. Inflation is derived from CPI.
- **Policy uncertainty:** Baker, Bloom, and Davis’s US and trade-policy indices, and Davis’s global index, through [Economic Policy Uncertainty](https://www.policyuncertainty.com/) and FRED; CC BY 4.0.
- **Geopolitical risk:** Caldara and Iacoviello, *Measuring Geopolitical Risk* (AER, 2022), [data and methodology](https://www.matteoiacoviello.com/gpr.htm); CC BY with attribution.

Source manifests record revisions, coverage, and checksums. Search interest, sampled outfit shares, and revised macroeconomic observations retain their separate meanings.

## Models and software

- **Qwen3-4B-GGUF:** [Qwen publisher](https://huggingface.co/Qwen/Qwen3-4B-GGUF), Q4_K_M, Apache-2.0. Used without fine-tuning. Revision and checksums: `models/local_llm.json`.
- **llama.cpp:** [official runtime](https://github.com/ggml-org/llama.cpp), MIT.
- **Python libraries:** NumPy, pandas, scikit-learn, joblib, and threadpoolctl (BSD licenses); xlrd (BSD); openpyxl (MIT); Matplotlib (Matplotlib license). Versions are listed in `requirements.txt`.
- **Research context:** Ma et al., [*Knowledge Enhanced Neural Fashion Trend Forecasting*](https://arxiv.org/abs/2005.03297) (ICMR 2020). No implementation or reported results were copied.

