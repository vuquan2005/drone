#!/usr/bin/env bash
set -euo pipefail

slides_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
report_dir="$slides_dir/../report"
output_dir="$slides_dir/assets/report"
work_dir="$(mktemp -d)"
trap 'rm -rf -- "$work_dir"' EXIT

cat > "$work_dir/slide-figures.tex" <<'TEX'
\documentclass[tikz,multi=tikzpicture,border=4pt]{standalone}
\usepackage{amsmath}
\usepackage{fontspec}
\usepackage{unicode-math}
\setmainfont{TeX Gyre Termes}
\setmathfont{TeX Gyre Termes Math}
\usetikzlibrary{arrows.meta,calc,positioning,shapes.geometric}
\newlabel{fig:design-imu-flow}{{bên trái}{}}

\begin{document}
\input{figures/ch02/quadrotor_layout}
\input{figures/ch02/mahony_filter}
\input{figures/ch02/cascade_control}
\input{figures/ch03/electrical/electrical_blocks}
\input{figures/ch03/controller/rate_control}
\input{figures/ch03/controller/angle_control}
\input{figures/ch03/controller/imu_flow}
\input{figures/ch03/controller/controller_flow}
\end{document}
TEX

cd "$report_dir"
if ! xelatex -interaction=nonstopmode -halt-on-error -output-directory="$work_dir" \
  "$work_dir/slide-figures.tex" > "$work_dir/xelatex.log" 2>&1; then
  cat "$work_dir/xelatex.log" >&2
  exit 1
fi

figure_names=(
  body-axes
  mahony-filter
  cascade
  electrical-system
  rate-loop
  attitude-loop
  imu-flow
  control-flow
)

for index in "${!figure_names[@]}"; do
  page=$((index + 1))
  pdftoppm -png -scale-to 1800 -f "$page" -l "$page" -singlefile \
    "$work_dir/slide-figures.pdf" "$work_dir/${figure_names[index]}"
done

pdftoppm -png -scale-to 1800 -singlefile \
  "figures/ch04/flight/experiment-moving.pdf" "$work_dir/flight-response"

mkdir -p "$output_dir"
for figure in "${figure_names[@]}" flight-response; do
  mv -- "$work_dir/$figure.png" "$output_dir/$figure.png"
done
