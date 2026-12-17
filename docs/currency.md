# Currency conversion

FastCalculator accepts currency amounts as suffixes, such as `100 usd`,
`50 €`, or `20 gbp`, and accepts `$900`, `£20`, `€20`, and `¥500` with the
symbol before the amount. Results display the currency after the amount.

Amounts in one currency add or compare without an exchange rate. For example,
`900 $ + 100 $` gives `1000 $`, and `$300 / $100` gives `3`. Converting
currencies or mixing different currencies needs an exchange rate:

```
100 usd in eur
500k usd in eur
1.2 million €
50 € + 20 usd
4.992,00 € + 260,00 €
```

FastCalculator uses the European Central Bank's daily reference rates, published
with EUR as the base currency. Rates are fetched from the
[ECB daily XML feed](https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml);
no API key is needed.

## Downloads are off by default

The `currency/download` setting starts as `False`. While downloads are off,
FastCalculator makes no network request and does not use a cached rate. Amounts
in one currency still calculate normally. A line that needs a missing rate to
convert or mix currencies shows `currency off: /currency-rates on` (in German,
`Währung aus: /currency-rates on`) in its result row. A group that contains
different currencies without rates shows the same hint for its total and value
statistics; `$count` remains available.

Enable downloads by typing `/currency-rates on`. This saves the setting, loads
any cached rates immediately, and requests the latest ECB rates once. Disable it
with `/currency-rates off`; the app drops rates from memory and reevaluates the
document. With no argument, `/currency-rates` toggles the setting. The setting
is saved across restarts.

When downloads are enabled but a rate is not available yet, the result row
shows `no rate yet` (German: `noch kein Kurs`). This can happen while the first
fetch is pending, if the fetch failed with no cache, or when the rate is not in
the ECB publication.

## Offline cache

Successful ECB responses are validated and cached in QSettings with their
publication date. When downloads are enabled at startup, the cached rates are
loaded first for immediate offline use, then one fetch checks for newer rates.
If that request fails, the cached rates remain available. Turning downloads off
keeps the cache but does not load or use it until downloads are enabled again.
There are no automatic retries or polling requests.

## Supported currency words

Suffix forms accept the symbols and names in this table. Prefix symbols are
limited to `$`, `£`, `€`, and `¥`, and must touch the amount. `$ 900`, `A$900`,
and `$900 cad` are invalid so another currency is not silently read as US dollars.

| Currency | Accepted suffixes |
|----------|-------------------|
| US dollar | `usd`, `dollar`, `dollars`, `$` |
| Euro | `eur`, `euro`, `euros`, `€` |
| Pound sterling | `gbp`, `£` |
| Japanese yen | `jpy`, `yen`, `¥` |
| Other ECB currencies | `bgn`, `chf`, `cad`, `aud`, `sek`, `nok`, `dkk`, `pln`, `czk`, `huf`, `ron`, `isk`, `hrk`, `try`, `inr`, `brl`, `cny`, `hkd`, `idr`, `ils`, `krw`, `mxn`, `myr`, `nzd`, `php`, `sgd`, `thb`, `zar` |

The ECB may no longer publish a rate for every supported code. Each currency
still adds up with itself without a rate; another currency needs a rate to be
combined or converted. See [persistent-settings.md](persistent-settings.md) for
the saved settings and [commands.md](commands.md) for the command reference.
