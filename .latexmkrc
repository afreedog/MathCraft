# Scope TeX lookup to this build. Prefer the bundled modules over older system copies.
my $sep = ($^O eq 'MSWin32') ? ';' : ':';
$ENV{'TEXINPUTS'} = join($sep, '.', './template', './template/elegantbook',
                        './template/exam-zh', ($ENV{'TEXINPUTS'} // ''), '');

$pdf_mode = 5;  # XeLaTeX
$bibtex_use = 0;  # This handout has no bibliography.
$out_dir = 'output';
$aux_dir = 'output/build';
# Both drivers read the root handout.tex and share the same working directory.
$do_cd = 0;
@default_files = ('template/handout-blank.tex', 'template/handout-full.tex');

# TeXstudio passes the active main file, sometimes without its extension.
my $main_pattern = qr/handout/;
my @edition_args;
for my $arg (@ARGV) {
    if ($arg =~ m{^(?:.*[/\\])?handout(?:\.tex)?$}i) {
        for my $file ('handout.tex', @default_files) {
            die "Missing handout entry: $file\n" unless -f $file;
        }
        push @edition_args, @default_files;
    }
    elsif ($arg eq '-pdf') {
        push @edition_args, '-pdfxe';
    }
    else {
        push @edition_args, $arg;
    }
}
@ARGV = @edition_args;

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
    if (!$saved && -f 'template/handout-check.py') {
        for my $name (sort keys %handout_checks) {
            my @eds = sort keys %{$handout_checks{$name}};
            my $rc = system('python', '-B', '-X', 'utf8', 'template/handout-check.py', $name, @eds);
            warn "Handout: review output/build/$name-check.txt or check Python and PyMuPDF.\n" if $rc;
        }
    }
    $? = $saved;
}
