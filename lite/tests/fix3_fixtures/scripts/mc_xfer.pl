#!/usr/bin/perl
# mc_xfer.pl - Meridian Card Services file transfer driver (SFTP / FTP batches)
# exit codes: 0 ok, 2 usage, 10 no files, 11 bad file name, 12 unknown host,
#             13 bad date, 14 transfer failed
use strict;
use warnings;
use Getopt::Long;
use File::Temp qw(tempfile);

my %HOSTS = (
    VIS  => { host => 'sftp.visa-gw.example',   port => 22,   user => 'mcs_xfer', proto => 'sftp',
              remote_put => '/inbound',  remote_get => '/outbound', key => '/opt/mcs/keys/vis_gw.key' },
    MCD  => { host => 'sftp.mc-gateway.example', port => 2222, user => 'mcs_xfer', proto => 'sftp',
              remote_put => '/in',       remote_get => '/out',      key => '/opt/mcs/keys/mcd_gw.key' },
    BANK => { host => 'ftp.bank-ach.example',   port => 21,   user => 'meridian', proto => 'ftp',
              remote_put => '/ach/in',   remote_get => '/ach/out',  passive => 1 },
);

my ($mode, $hostkey, $date, $dir, $files, $dry, $seq) = ('', '', '', '.', '', 0, '');
GetOptions('mode=s' => \$mode, 'host=s' => \$hostkey, 'date=s' => \$date, 'dir=s' => \$dir,
           'files=s' => \$files, 'dry-run' => \$dry, 'seq=s' => \$seq) or exit 2;
exit usage() unless $mode =~ /^(put|get)$/ && $hostkey && $date;

my $h = $HOSTS{uc $hostkey};
unless ($h) { print "ERROR unknown host $hostkey\n"; exit 12; }
exit_bad_date($date) unless valid_date($date);

# ---- file name rules ----
# outbound settlement : MCS_SETL_<HOST>_<YYYYMMDD>_<NNN>.dat
# inbound ack         : ACK_<YYYYMMDD>_<NNN>.csv
my @names;
if ($mode eq 'put') {
    my @cand = $files ne '' ? split(/,/, $files) : scan_dir($dir);
    foreach my $f (@cand) {
        if ($f !~ /^MCS_SETL_(VIS|MCD|BANK)_(\d{8})_(\d{3})\.dat$/) {
            print "ERROR bad file name $f\n"; exit 11;
        }
        my ($hk, $d, $n) = ($1, $2, $3);
        next unless $hk eq uc $hostkey;
        next unless $d eq $date;
        if ($n eq '000') { print "ERROR bad sequence in $f\n"; exit 11; }
        next if $seq ne '' && $n ne sprintf('%03d', $seq);
        push @names, $f;
    }
    @names = sort @names;
    if (!@names) { print "NOFILES\n"; exit 10; }
    unless ($dry) {
        foreach my $f (@names) {
            unless (-f "$dir/$f") { print "ERROR missing local file $f\n"; exit 10; }
        }
    }
} else {
    my $pat = $seq ne '' ? sprintf('ACK_%s_%03d.csv', $date, $seq) : "ACK_${date}_*.csv";
    push @names, $pat;
}

my @batch;
if ($h->{proto} eq 'sftp') {
    push @batch, "# sftp batch " . uc($hostkey) . " mode=$mode";
    if ($mode eq 'put') {
        push @batch, "cd $h->{remote_put}";
        foreach my $f (@names) {
            push @batch, "put $dir/$f $f.tmp";
            push @batch, "rename $f.tmp $f";
        }
    } else {
        push @batch, "cd $h->{remote_get}";
        push @batch, "lcd $dir";
        push @batch, "mget $_" foreach @names;
    }
    push @batch, "bye";
} else {
    push @batch, "# ftp script " . uc($hostkey) . " mode=$mode";
    push @batch, "open $h->{host} $h->{port}";
    push @batch, "user $h->{user} \$MCS_FTP_PASS";
    push @batch, "passive" if $h->{passive};
    push @batch, "binary";
    if ($mode eq 'put') {
        push @batch, "cd $h->{remote_put}";
        push @batch, "put $dir/$_ $_" foreach @names;
    } else {
        push @batch, "cd $h->{remote_get}";
        push @batch, "lcd $dir";
        push @batch, "mget $_" foreach @names;
    }
    push @batch, "quit";
}

if ($dry) {
    print "$_\n" foreach @batch;
    print "DRYRUN files=" . scalar(@names) . "\n";
    exit 0;
}

my ($fh, $bfile) = tempfile('mcxferXXXXXX', TMPDIR => 1, UNLINK => 1);
print $fh "$_\n" foreach @batch;
close $fh;
my @cmd = $h->{proto} eq 'sftp'
    ? ('sftp', '-b', $bfile, '-P', $h->{port}, '-i', $h->{key}, "$h->{user}\@$h->{host}")
    : ('ftp', '-n', '-i', '-v', '-s:' . $bfile);
my $rc = system(@cmd);
if ($rc != 0) { print "ERROR transfer failed rc=" . ($rc >> 8) . "\n"; exit 14; }
print "OK files=" . scalar(@names) . "\n";
exit 0;

sub scan_dir {
    my ($d) = @_;
    opendir(my $dh, $d) or return ();
    my @f = grep { /^MCS_SETL_/ } readdir($dh);
    closedir $dh;
    return @f;
}

sub valid_date {
    my ($d) = @_;
    return 0 unless $d =~ /^(\d{4})(\d{2})(\d{2})$/;
    my ($y, $m, $dd) = ($1, $2, $3);
    return 0 if $m < 1 || $m > 12 || $dd < 1 || $y < 2000;
    my @dim = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31);
    $dim[1] = 29 if ($y % 4 == 0 && $y % 100 != 0) || $y % 400 == 0;
    return $dd <= $dim[$m - 1];
}

sub exit_bad_date { print "ERROR bad date $_[0]\n"; exit 13; }

sub usage {
    print STDERR "usage: mc_xfer.pl --mode put|get --host VIS|MCD|BANK --date YYYYMMDD [--seq N] [--dir D] [--files a,b] [--dry-run]\n";
    return 2;
}
