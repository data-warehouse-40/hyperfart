# fish completion for hyperfart-plot

complete -c hyperfart-plot -f
complete -c hyperfart-plot -l metric -d 'Select a metric from every measurement (repeatable)' -r
complete -c hyperfart-plot -l reference-metrics -d 'Use reference metric labels, units, and MiB scaling'
complete -c hyperfart-plot -l time-unit -d 'Convert time summary fields' -r -a 'second millisecond'
complete -c hyperfart-plot -l histogram -d 'Print a deterministic ASCII histogram per command'
complete -c hyperfart-plot -l log-count -d 'Scale histogram bars by log(count + 1)'
complete -c hyperfart-plot -l bins -d 'Set histogram bin count' -r
complete -c hyperfart-plot -l min -d 'Set histogram lower bound' -r
complete -c hyperfart-plot -l t-min -d 'Set histogram lower bound' -r
complete -c hyperfart-plot -l max -d 'Set histogram upper bound' -r
complete -c hyperfart-plot -l t-max -d 'Set histogram upper bound' -r
complete -c hyperfart-plot -l progression -d 'Print a deterministic ASCII progression chart per command'
complete -c hyperfart-plot -s w -l moving-average-width -d 'Set moving-average window width' -r
complete -c hyperfart-plot -l no-moving-average -d 'Omit the moving-average curve'
complete -c hyperfart-plot -l whisker -d 'Print a deterministic ASCII box-and-whisker chart per command'
complete -c hyperfart-plot -l sort-by -d 'Sort whisker panels' -r -a 'median'
complete -c hyperfart-plot -l comparison -d 'Print a deterministic ASCII comparison across input files'
complete -c hyperfart-plot -l parametrized -d 'Print a deterministic ASCII parametrized errorbar chart'
complete -c hyperfart-plot -l log-x -d 'Use a logarithmic parameter x axis'
complete -c hyperfart-plot -l log-y -d 'Use a logarithmic metric y axis'
complete -c hyperfart-plot -l log-time -d 'Use a logarithmic metric y axis'
complete -c hyperfart-plot -l labels -d 'Set comma-separated histogram and whisker labels' -r
complete -c hyperfart-plot -l benchmark-names -d 'Set comma-separated comparison file labels' -r
complete -c hyperfart-plot -l titles -d 'Set comma-separated parametrized file titles' -r
complete -c hyperfart-plot -l percentiles -d 'Print deterministic ASCII percentiles per command'
complete -c hyperfart-plot -l svg -d 'Write a self-contained SVG chart' -r -F
complete -c hyperfart-plot -l html -d 'Write a self-contained HTML chart' -r -F
complete -c hyperfart-plot -l title -d 'Set the SVG and HTML chart title' -r
complete -c hyperfart-plot -l summary-json -d 'Write a deterministic summary JSON file' -r -F
complete -c hyperfart-plot -l help -d 'Print help'
complete -c hyperfart-plot -l version -d 'Print version'
complete -c hyperfart-plot -F
