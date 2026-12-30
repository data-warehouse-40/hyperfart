#compdef hyperfart-plot

_hyperfart_plot() {
    _arguments -s \
        '--metric[Select NAME from every measurement; repeat for multiple metrics in command-line order (default: primary_metric)]:metric:' \
        '--reference-metrics[Use reference metric labels, units, and MiB scaling (10 metrics)]' \
        '--time-unit[Convert time_* summary fields to seconds or milliseconds]:unit:(second millisecond)' \
        '--histogram[Print a deterministic ASCII histogram per command]' \
        '--log-count[Scale histogram bars by log(count + 1)]' \
        '--bins[Histogram bin count, 1..100 (default: 10)]:bins:' \
        '--min[Histogram lower bound; bins span VALUE to data maximum (default: data minimum)]:value:' \
        '--t-min[Histogram lower bound; bins span VALUE to data maximum (default: data minimum)]:value:' \
        '--max[Histogram upper bound; bins span data minimum to VALUE (default: data maximum)]:value:' \
        '--t-max[Histogram upper bound; bins span data minimum to VALUE (default: data maximum)]:value:' \
        '--progression[Print a deterministic ASCII progression chart per command]' \
        '(-w --moving-average-width)'{-w,--moving-average-width}'[Moving-average window width, 1..10000 (default: samples/5)]:width:' \
        '--no-moving-average[Omit the moving-average curve]' \
        '--whisker[Print a deterministic ASCII box-and-whisker chart per command]' \
        '--sort-by[Sort whisker panels by median (requires --whisker)]:order:(median)' \
        '--comparison[Print a deterministic ASCII comparison across input files]' \
        '--parametrized[Print a deterministic ASCII parametrized errorbar chart]' \
        '--log-x[Use a logarithmic parameter x axis (requires --parametrized)]' \
        '--log-y[Use a logarithmic metric y axis (requires --parametrized)]' \
        '--log-time[Use a logarithmic metric y axis (requires --parametrized)]' \
        '--labels[Comma-separated histogram and whisker labels (one per result)]:text:' \
        '--benchmark-names[Comma-separated comparison file labels (one per file)]:text:' \
        '--titles[Comma-separated parametrized file titles (one per file)]:text:' \
        '--percentiles[Print deterministic ASCII percentiles per command]' \
        '--svg[Write a self-contained SVG chart to FILE]:file:_files' \
        '--html[Write a self-contained HTML chart to FILE]:file:_files' \
        '--title[Set the SVG and HTML chart title (requires --svg or --html)]:text:' \
        '--summary-json[Write a deterministic summary JSON file to FILE]:file:_files' \
        '--help[Print this help and exit 0]' \
        '--version[Print hyperfart-plot 0.1.0 and exit 0]' \
        '*:input file:_files'
}

_hyperfart_plot "$@"
