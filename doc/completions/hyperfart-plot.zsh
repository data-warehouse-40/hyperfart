#compdef hyperfart-plot

_hyperfart_plot() {
    _arguments -s \
        '--metric[Select a metric from every measurement (repeatable)]:metric:' \
        '--reference-metrics[Use reference metric labels, units, and MiB scaling]' \
        '--time-unit[Convert time summary fields]:unit:(second millisecond)' \
        '--histogram[Print a deterministic ASCII histogram per command]' \
        '--log-count[Scale histogram bars by log(count + 1)]' \
        '--bins[Set histogram bin count]:bins:' \
        '--min[Set histogram lower bound]:value:' \
        '--t-min[Set histogram lower bound]:value:' \
        '--max[Set histogram upper bound]:value:' \
        '--t-max[Set histogram upper bound]:value:' \
        '--progression[Print a deterministic ASCII progression chart per command]' \
        '(-w --moving-average-width)'{-w,--moving-average-width}'[Set moving-average window width]:width:' \
        '--no-moving-average[Omit the moving-average curve]' \
        '--whisker[Print a deterministic ASCII box-and-whisker chart per command]' \
        '--sort-by[Sort whisker panels]:order:(median)' \
        '--comparison[Print a deterministic ASCII comparison across input files]' \
        '--parametrized[Print a deterministic ASCII parametrized errorbar chart]' \
        '--log-x[Use a logarithmic parameter x axis]' \
        '--log-y[Use a logarithmic metric y axis]' \
        '--log-time[Use a logarithmic metric y axis]' \
        '--labels[Set comma-separated histogram and whisker labels]:text:' \
        '--benchmark-names[Set comma-separated comparison file labels]:text:' \
        '--titles[Set comma-separated parametrized file titles]:text:' \
        '--percentiles[Print deterministic ASCII percentiles per command]' \
        '--svg[Write a self-contained SVG chart]:file:_files' \
        '--html[Write a self-contained HTML chart]:file:_files' \
        '--title[Set the SVG and HTML chart title]:text:' \
        '--summary-json[Write a deterministic summary JSON file]:file:_files' \
        '--help[Print help]' \
        '--version[Print version]' \
        '*:input file:_files'
}

_hyperfart_plot "$@"
