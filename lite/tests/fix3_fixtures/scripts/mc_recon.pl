#!/usr/bin/perl
# mc_recon.pl - reconcile mcsettle output against bank acknowledgement CSV
# exit: 0 exact, 1 within tolerance, 21 amount diff, 22 missing/extra,
#       23 bank rejects only, 24 file/format error, 25 aggregate diff over limit
use strict;
use warnings;
use Getopt::Long;

my ($settle, $ack, $tol, $limit) = ('', '', 1, 100);
GetOptions('settle=s' => \$settle, 'ack=s' => \$ack, 'tol=i' => \$tol, 'total-limit=i' => \$limit)
    or exit 24;
unless ($settle && $ack) { print STDERR "usage: mc_recon.pl --settle F --ack F [--tol N] [--total-limit N]\n"; exit 24; }

open(my $sf, '<', $settle) or do { print "ERROR cannot open settlement file\n"; exit 24; };
open(my $af, '<', $ack)    or do { print "ERROR cannot open ack file\n"; exit 24; };

my (%s, %a, @sorder);
while (my $l = <$sf>) {
    $l =~ s/\r?\n$//;
    if ($l =~ /^E\d\d /) { print "ERROR settlement file is an error file: $l\n"; exit 24; }
    next unless $l =~ /^S/;
    if (length($l) != 1 + 10 + 8 + 8 + 1 + 3 + 6 * 13) { print "ERROR bad S record length\n"; exit 24; }
    my $id  = trim(substr($l, 1, 10));
    my $mer = trim(substr($l, 11, 8));
    my $net = substr($l, 1 + 10 + 8 + 8 + 1 + 3 + 5 * 13, 13);
    $net =~ /^([+-])(\d{12})$/ or do { print "ERROR bad net field for $id\n"; exit 24; };
    $s{$id} = { mer => $mer, net => ($1 eq '-' ? -1 : 1) * $2 };
}
close $sf;

my $first = <$af>;
unless (defined $first && $first =~ /^txn_id,merchant,net_cents,status/) {
    print "ERROR bad ack header\n"; exit 24;
}
while (my $l = <$af>) {
    $l =~ s/\r?\n$//;
    next if $l eq '';
    my @c = split /,/, $l, -1;
    if (@c != 4 || $c[2] !~ /^-?\d+$/ || $c[3] !~ /^(ACK|REJ)$/) { print "ERROR bad ack line: $l\n"; exit 24; }
    $a{ $c[0] } = { mer => $c[1], net => $c[2] + 0, st => $c[3] };
}
close $af;

my %cnt = (matched => 0, rounding => 0, amount => 0, missing => 0, extra => 0, bankrej => 0);
my ($stot, $atot, $absdiff) = (0, 0, 0);
my %all = map { $_ => 1 } (keys %s, keys %a);
foreach my $id (sort keys %all) {
    my ($x, $y) = ($s{$id}, $a{$id});
    if ($x && !$y) { $cnt{missing}++; $stot += $x->{net}; printf "MISSING|%s|%s|%d\n", $id, $x->{mer}, $x->{net}; next; }
    if (!$x && $y) { $cnt{extra}++;   $atot += $y->{net}; printf "EXTRA|%s|%s|%d\n", $id, $y->{mer}, $y->{net}; next; }
    $stot += $x->{net}; $atot += $y->{net};
    if ($y->{st} eq 'REJ') { $cnt{bankrej}++; printf "BANKREJ|%s|%s|%d\n", $id, $x->{mer}, $x->{net}; next; }
    my $d = $y->{net} - $x->{net};
    my $ad = abs($d);
    $absdiff += $ad;
    if ($ad == 0) { $cnt{matched}++; }
    elsif ($ad <= $tol) { $cnt{rounding}++; printf "ROUNDING|%s|%s|%d\n", $id, $x->{mer}, $d; }
    else { $cnt{amount}++; printf "AMOUNT|%s|%s|%d\n", $id, $x->{mer}, $d; }
}
printf "SUMMARY matched=%d rounding=%d amount=%d missing=%d extra=%d bankrej=%d settle_total=%d ack_total=%d absdiff=%d\n",
    @cnt{qw(matched rounding amount missing extra bankrej)}, $stot, $atot, $absdiff;

my $rc = 0;
if    ($cnt{missing} || $cnt{extra}) { $rc = 22; }
elsif ($cnt{amount})                 { $rc = 21; }
elsif ($cnt{bankrej})                { $rc = 23; }
elsif ($absdiff > $limit)            { $rc = 25; }
elsif ($cnt{rounding})               { $rc = 1; }
exit $rc;

sub trim { my $v = shift; $v =~ s/^\s+|\s+$//g; return $v; }
