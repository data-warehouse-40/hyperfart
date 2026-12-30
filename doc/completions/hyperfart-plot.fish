# fish completion for hyperfart-plot

complete -c hyperfart-plot -f
complete -c hyperfart-plot -l metric -d 'Select NAME from every measurement; repeat for multiple metrics in command-line order (default: primary_metric)' -r
complete -c hyperfart-plot -l reference-metrics -d 'Use reference metric labels, units, and MiB scaling (10 metrics)'
complete -c hyperfart-plot -l time-unit -d 'Convert time_* summary fields to seconds or milliseconds' -r -a 'second millisecond'
complete -c hyperfart-plot -l histogram -d 'Print a deterministic ASCII histogram per command'
complete -c hyperfart-plot -l log-count -d 'Scale histogram bars by log(count + 1)'
complete -c hyperfart-plot -l bins -d 'Histogram bin count, 1..100 (default: 10)' -r
complete -c hyperfart-plot -l min -d 'Histogram lower bound; bins span VALUE to data maximum (default: data minimum)' -r
complete -c hyperfart-plot -l t-min -d 'Histogram lower bound; bins span VALUE to data maximum (default: data minimum)' -r
complete -c hyperfart-plot -l max -d 'Histogram upper bound; bins span data minimum to VALUE (default: data maximum)' -r
complete -c hyperfart-plot -l t-max -d 'Histogram upper bound; bins span data minimum to VALUE (default: data maximum)' -r
complete -c hyperfart-plot -l progression -d 'Print a deterministic ASCII progression chart per command'
complete -c hyperfart-plot -s w -l moving-average-width -d 'Moving-average window width, 1..10000 (default: samples/5)' -r
complete -c hyperfart-plot -l no-moving-average -d 'Omit the moving-average curve'
complete -c hyperfart-plot -l whisker -d 'Print a deterministic ASCII box-and-whisker chart per command'
complete -c hyperfart-plot -l sort-by -d 'Sort whisker panels by median (requires --whisker)' -r -a 'median'
complete -c hyperfart-plot -l comparison -d 'Print a deterministic ASCII comparison across input files'
complete -c hyperfart-plot -l parametrized -d 'Print a deterministic ASCII parametrized errorbar chart'
complete -c hyperfart-plot -l log-x -d 'Use a logarithmic parameter x axis (requires --parametrized)'
complete -c hyperfart-plot -l log-y -d 'Use a logarithmic metric y axis (requires --parametrized)'
complete -c hyperfart-plot -l log-time -d 'Use a logarithmic metric y axis (requires --parametrized)'
complete -c hyperfart-plot -l labels -d 'Comma-separated histogram and whisker labels (one per result)' -r
complete -c hyperfart-plot -l benchmark-names -d 'Comma-separated comparison file labels (one per file)' -r
complete -c hyperfart-plot -l titles -d 'Comma-separated parametrized file titles (one per file)' -r
complete -c hyperfart-plot -l percentiles -d 'Print deterministic ASCII percentiles per command'
complete -c hyperfart-plot -l svg -d 'Write a self-contained SVG chart to FILE' -r -F
complete -c hyperfart-plot -l html -d 'Write a self-contained HTML chart to FILE' -r -F
complete -c hyperfart-plot -l title -d 'Set the SVG and HTML chart title (requires --svg or --html)' -r
complete -c hyperfart-plot -l summary-json -d 'Write a deterministic summary JSON file to FILE' -r -F
complete -c hyperfart-plot -l help -d 'Print this help and exit 0'
complete -c hyperfart-plot -l version -d 'Print hyperfart-plot 0.1.0 and exit 0'
complete -c hyperfart-plot -F
