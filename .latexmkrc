# Scope TeX lookup to this build. Prefer the bundled modules over older system copies.
my $sep = ($^O eq 'MSWin32') ? ';' : ':';
$ENV{'TEXINPUTS'} = join($sep, '.', './template', './vendor/elegantbook',
                        './vendor/exam-zh', ($ENV{'TEXINPUTS'} // ''), '');

$pdf_mode = 5;  # XeLaTeX
$bibtex_use = 0;  # This handout has no bibliography.
$out_dir = 'handout-pdf';
$aux_dir = 'handout-build';
@default_files = (
    'handout-blank.tex',
    'handout-full.tex',
);

# TeXstudio passes the active main file. Build both editions from each root.
my $main_pattern = qr/handout/;
my $edition_requested = grep {
    m{(?:^|[/\\])${main_pattern}(?:-(?:blank|full))?(?:\.tex)?$}
} @ARGV;
if ($edition_requested) {
    my @edition_args;
    for my $argument (@ARGV) {
        if ($argument =~ m{^(.*[/\\])?(${main_pattern})(?:\.tex)?$}) {
            my $directory = defined($1) ? $1 : '';
            my $main_file = $2;
            for my $suffix ('', '-blank', '-full') {
                my $file = $directory . $main_file . $suffix . '.tex';
                die "Missing handout entry: $file\n" unless -f $file;
            }
            push @edition_args,
                $directory . $main_file . '-blank.tex',
                $directory . $main_file . '-full.tex';
        }
        elsif ($argument eq '-pdf') {
            push @edition_args, '-pdfxe';
        }
        else {
            push @edition_args, $argument;
        }
    }
    @ARGV = @edition_args;
}


# Check the requested PDFs once after latexmk exits, including an up-to-date build.
# Pass the entry name only. A clean or a failed build must not certify stale output.
my %handout_checks;
my $skip_check = grep { /^(?:-[cC]|-CA|-ggonly|-commands|-version|-v|-help|-norc|-pvc|-diagnostics|-rules|-deps-only)$/ } @ARGV;
if (!$skip_check) {
    my @inputs = grep { /\.tex$/i } @ARGV;
    @inputs = @default_files unless @inputs;
    for my $tex (@inputs) {
        if ($tex =~ m{(?:^|[/\\])($main_pattern)-(blank|full)\.tex$}) {
            $handout_checks{$1}{$2} = 1;
        }
    }
}
END {
    my $saved = $?;
    if (!$saved && -f 'tools/handout-check.py') {
        for my $name (sort keys %handout_checks) {
            my @eds = sort keys %{$handout_checks{$name}};
            my $rc = system('python', '-B', '-X', 'utf8', 'tools/handout-check.py', $name, @eds);
            warn "Handout: review handout-build/$name-check.txt or check Python and PyMuPDF.\n" if $rc;
        }
    }
    $? = $saved;
}
