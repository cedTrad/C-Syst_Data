import json

def calculate_and_save_thresholds(data, indicator_cols, symbols, output_file='thresholds.json', append=False):
    thresholds = {}
    
    if append:
        try:
            with open(output_file, 'r') as f:
                thresholds = json.load(f)
        except:
            pass
    
    for col in indicator_cols:
        if col not in thresholds:
            thresholds[col] = {}
        
        for symbol in symbols:
            df = data[symbol].to_pandas()
            quantiles = df[col].quantile([0.1, 0.25, 0.33, 0.5, 0.66, 0.75, 0.9])
            thresholds[col][symbol] = {
                'q10': float(quantiles[0.1]),
                'q25': float(quantiles[0.25]),
                'q33': float(quantiles[0.33]),
                'q50': float(quantiles[0.50]),
                'q66' : float(quantiles[0.66]),
                'q75': float(quantiles[0.75]),
                'q90': float(quantiles[0.9])
            }
    
    with open(output_file, 'w') as f:
        json.dump(thresholds, f, indent=2)
    
    return thresholds