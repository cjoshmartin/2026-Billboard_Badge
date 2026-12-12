#!/usr/bin/env node
'use strict';

// Host-only generator for the calendar's runtime fonts (R3, D-42).
//
//   node firmware/tools/build_calendar_fonts.js <lv_font_conv dir> <ttf dir> [output dir] [--update-hashes]
//
// <ttf dir> holds the sources (fetch them with the commands in
// firmware/badge/data/fonts/README.txt); each one's SHA-256 is checked:
//   Montserrat-Medium.ttf    LVGL v9.2.2's (the built-in fonts' source, v7.200)
//   Montserrat-SemiBold.ttf  JulietaUla/Montserrat tag v7.200
//   Montserrat-Bold.ttf      JulietaUla/Montserrat tag v7.200
//   FontAwesome5.woff        LVGL v9.2.2's (only U+F021, drawn as U+21BB)
// The options match LVGL's own built-in fonts (lv_font_conv 1.5.3, 4 bpp,
// light hinting, no compression, fast kerning), so the new sizes look like
// the built-in 16 and 24 next to them. Every output is checked against its
// expected SHA-256 unless --update-hashes is given (then the hashes print).
const fs = require('fs');
const path = require('path');
const os = require('os');
const crypto = require('crypto');
const { execFileSync } = require('child_process');

const args = process.argv.slice(2).filter(a => a !== '--update-hashes');
const updating = process.argv.includes('--update-hashes');
const [converterArg, ttfArg, outputArg] = args;
if (!converterArg || !ttfArg || args.length > 3) {
  console.error('Usage: node build_calendar_fonts.js <lv_font_conv package directory> <ttf directory> [output directory] [--update-hashes]');
  process.exit(1);
}

const converter = path.resolve(converterArg);
const ttfDir = path.resolve(ttfArg);
const output = outputArg ? path.resolve(outputArg) : path.resolve(__dirname, '../badge/data/fonts');
const sha256 = data => crypto.createHash('sha256').update(data).digest('hex');

const SOURCES = {
  'Montserrat-Medium.ttf': '421f26b23e2be6b98373d32acd3cb2897b154d4bf0a77d26534ce476e4cbed53',
  'Montserrat-SemiBold.ttf': 'fe698339382c45be7a3fb843908ad6f1990f6c2f7683322216deb58db8d082cb',
  'Montserrat-Bold.ttf': '0173e2eaf1a0382c57cb27de557dbde928d959ceb94f632cb16fcfe9fea0d128',
  'FontAwesome5.woff': 'f4e42f6cd69e5dbdcccc0f2f5be136cebde0e427641e45403bf9173a92da95f4',
};

// ASCII, degree, middle dot, en and em dash, bullet, ellipsis (plus the
// arrow below). cal/screens/metrics.py's CHARS for these fonts must match;
// anything else is mapped or dropped by cal/screens/fonts.clean().
const RANGE = '0x20-0x7E,0xB0,0xB7,0x2013,0x2014,0x2022,0x2026';
// U+21BB (clockwise open circle arrow) from LVGL's refresh symbol.
const ARROW = '0xF021=>0x21BB';

const PROFILES = [
  { name: 'montserrat-18-medium.bin', ttf: 'Montserrat-Medium.ttf', size: 18, hash: 'b34c0fec1c23670d9e7097c14ed4088e1e5abb96895c2b5a144b1f413568ffce' },
  { name: 'montserrat-18-semibold.bin', ttf: 'Montserrat-SemiBold.ttf', size: 18, hash: 'e18f553fe96ed2d50da744aee7220df565b78584b566245bfc51b1826f4bfe5e' },
  { name: 'montserrat-18-bold.bin', ttf: 'Montserrat-Bold.ttf', size: 18, hash: '936e71cc9bc1dd09e986b48584e55037219a805204dc53ff74b50f583749c73e' },
  { name: 'montserrat-20-medium.bin', ttf: 'Montserrat-Medium.ttf', size: 20, hash: 'fe2dc10e3dbf793639fa32003f66fcd55563faf17509bc73e9b580a0f1c8d46c' },
];

if (JSON.parse(fs.readFileSync(path.join(converter, 'package.json'))).version !== '1.5.3') {
  throw new Error('This generator requires lv_font_conv 1.5.3');
}
for (const [name, hash] of Object.entries(SOURCES)) {
  if (sha256(fs.readFileSync(path.join(ttfDir, name))) !== hash) {
    throw new Error(name + ' is not the verified source (SHA-256 differs)');
  }
}

const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'calendar-fonts-'));
try {
  const generated = [];
  for (const p of PROFILES) {
    const out = path.join(temporary, p.name);
    execFileSync(process.execPath, [path.join(converter, 'lv_font_conv.js'),
      '--font', path.join(ttfDir, p.ttf), '--range', RANGE,
      '--font', path.join(ttfDir, 'FontAwesome5.woff'), '--range', ARROW,
      '--size', String(p.size), '--bpp', '4',
      '--no-compress', '--no-prefilter', '--force-fast-kern-format',
      '--format', 'bin', '-o', out], { stdio: 'inherit' });
    const binary = fs.readFileSync(out);
    const h = sha256(binary);
    if (!updating && h !== p.hash) {
      throw new Error('Generated font does not match the expected hash: ' + p.name + ' ' + h);
    }
    generated.push([p, binary, h]);
  }
  fs.mkdirSync(output, { recursive: true });
  let total = 0;
  for (const [p, binary, h] of generated) {
    fs.writeFileSync(path.join(output, p.name), binary);
    total += binary.length;
    console.log(p.name + ' ' + binary.length + ' bytes ' + h);
  }
  console.log('total ' + total + ' bytes');
} finally {
  fs.rmSync(temporary, { recursive: true, force: true });
}
