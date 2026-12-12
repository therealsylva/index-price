#include <bits/stdc++.h>
using namespace std;
using I = long long;
const I S = 1000000000;
const int N = 29, M = 37;
struct Band {
  I r, l, u;
};
struct Game {
  I t;
  string id;
  int team;
  Band next;
  bool europe;
};
struct Market {
  string symbol, upcoming;
  vector<Game> games;
  int idx = 0, team = -1, reg = 0, life = 0, length = 1;
  Band base{}, b{};
  I p = 0, o = 0, h = 0, l = 0;
  double flow = 0, sigma = 1, activity = 1, form = 0, target = 0;
  ofstream file;
};
Market m[M];
pair<int, int> pairs[M];
mt19937_64 engine(4122026);
normal_distribution<double> noise;
double z() { return noise(engine); }
string iso(time_t t) {
  char b[32];
  strftime(b, 32, "%FT%TZ", gmtime(&t));
  return b;
}
Band pairBand(Band a, Band b) {
  // Use wide integer products to avoid overflow when magnitudes exceed 3
  // billion.
  using W = __int128;
  Band low = W(a.l) * b.r <= W(b.l) * a.r ? a : b;
  Band high = W(a.u) * b.r >= W(b.u) * a.r ? a : b;
  W top = W(S) * a.r, den = W(b.r) * high.r;
  return {I(top / b.r), I(top * low.l / (W(b.r) * low.r)),
          I((top * high.u + den - 1) / den)};
}
void constrain() {
  for (int pass = 0; pass < 60; pass++) {
    bool good = true;
    for (int i = N; i < M; i++) {
      auto [x, y] = pairs[i];
      auto &a = m[x], &b = m[y], &r = m[i];
      r.p = I(__int128(S) * a.p / b.p);
      if (r.p >= r.b.l && r.p <= r.b.u)
        continue;
      good = false;
      double f = sqrt(double(clamp(r.p, r.b.l + 64, r.b.u - 64)) / r.p);
      a.p = clamp(llround(a.p * f), a.b.l, a.b.u);
      b.p = clamp(llround(b.p / f), b.b.l, b.b.u);
    }
    if (good)
      return;
  }
  throw runtime_error("joint band convergence");
}
const char *names[] = {"BULL_FLAG",     "BEAR_FLAG",   "DOUBLE_BOTTOM",
                       "DOUBLE_TOP",    "COMPRESSION", "RANGE",
                       "RELATIVE_VALUE"};
double shape(int k, double phase) {
  static double v[][7] = {{-.5, .1, .65, .39, .46, .30, .85},
                          {.5, -.1, -.65, -.39, -.46, -.30, -.85},
                          {.25, -.60, .12, -.57, .10, .35, .72},
                          {-.25, .60, -.12, .57, -.10, -.35, -.72},
                          {-.45, .45, -.30, .30, -.15, .15, .02},
                          {-.30, .36, -.32, .34, -.30, .36, -.12}};
  double q = phase * 6;
  int j = min(5, int(q));
  double w = q - j;
  w = w * w * (3 - 2 * w);
  return v[k][j] * (1 - w) + v[k][j + 1] * w;
}
void context(Market &a, I t) {
  a.form *= .9996;
  a.activity = 1;
  a.upcoming = "";
  bool live = false;
  if (a.idx < int(a.games.size())) {
    auto &g = a.games[a.idx];
    if (t == g.t + 130 * 60) {
      if (g.next.r) {
        a.form = clamp(.55 * a.form + 22 * log(double(g.next.r) / a.base.r),
                       -1., 1.);
        a.base = g.next;
      }
      a.idx++;
      a.life = 0;
    }
  }
  if (a.idx < int(a.games.size())) {
    auto &g = a.games[a.idx];
    double hours = (g.t - t) / 3600.;
    if (hours <= 72) {
      a.upcoming = g.id;
      a.activity += exp(-max(0., hours) / 12) * (g.europe ? 1.5 : 1.);
    }
    if (hours <= 0) {
      live = true;
      a.team = g.team;
      a.activity = g.europe ? 7. : 5.5;
    }
  }
  a.b = live ? Band{a.base.r, a.base.r * 88 / 100, (a.base.r * 112 + 99) / 100}
             : a.base;
  a.p = clamp(a.p, a.b.l, a.b.u);
  if (a.life <= 0) {
    a.length = a.life = 72 + engine() % 800;
    double signal = a.form + .6 * z();
    a.reg = abs(signal) > .65 ? (signal > 0 ? 0 : 1) : 2 + engine() % 4;
  }
  double bias =
      .23 * a.form + .71 * shape(a.reg, 1. - double(a.life--) / a.length);
  a.target = a.b.r + bias * (bias > 0 ? a.b.u - a.b.r : a.b.r - a.b.l);
}
int main() {
  map<string, int> ids;
  string cmd, x, y, source, comp;
  int n = 0, j = N;
  while (cin >> cmd) {
    if (cmd == "base") {
      auto &a = m[n];
      cin >> a.symbol >> a.base.r >> a.base.l >> a.base.u;
      ids[a.symbol] = n++;
      a.p = a.base.r;
    } else if (cmd == "pair") {
      cin >> x >> y;
      pairs[j] = {ids.at(x), ids.at(y)};
      m[j].symbol = x + "-" + y;
      m[j++].reg = 6;
    } else if (cmd == "game") {
      Game g;
      cin >> g.t >> g.id >> x >> y >> g.next.r >> g.next.l >> g.next.u >>
          source >> comp;
      g.europe = comp == "UCL" || comp == "UEL";
      g.team = ids.at(y);
      m[ids.at(x)].games.push_back(g);
    } else
      throw runtime_error("bad tape");
  }
  assert(n == N && j == M);
  for (auto &a : m) {
    a.file.exceptions(ios::badbit | ios::failbit);
    a.file.open("prices/" + a.symbol + ".csv");
    a.file << "openTime,closeTime,openMicros,highMicros,lowMicros,closeMicros,"
              "referenceMicros,lowerMicros,upperMicros,nextMatchId,regime,"
              "volumeUsd\n";
  }
  for (I t = 1754006400; t < 1797033600; t += 300) {
    int hour = (t / 3600) % 24;
    double session =
        (hour < 6    ? .47
         : hour < 13 ? .8
         : hour < 22 ? 1.35
                     : .83) *
        ((t / 86400 + 4) % 7 == 0 || (t / 86400 + 4) % 7 == 6 ? 1.17 : 1.);
    for (int i = 0; i < N; i++)
      context(m[i], t);
    for (int i = N; i < M; i++) {
      auto [x, y] = pairs[i];
      auto &a = m[i];
      a.b = pairBand(m[x].b, m[y].b);
      a.activity = max(m[x].activity, m[y].activity);
      a.upcoming = m[x].upcoming + "|" + m[y].upcoming;
    }
    constrain();
    for (auto &a : m)
      a.o = a.h = a.l = a.p;
    for (int tick = 0; tick < 5; tick++) {
      double shared = z();
      double shocks[N];
      for (double &v : shocks)
        v = z();
      for (int i = 0; i < N; i++) {
        auto &a = m[i];
        double shock = .19 * shared + .84 * shocks[i] +
                       (a.team >= 0 && a.team != i ? .45 * shocks[a.team] : 0);
        a.flow = .91 * a.flow + .13 * z();
        a.sigma = clamp(.975 * a.sigma + .025 + .066 * z(), .35, 2.4);
        double vol = .000225 * a.activity * sqrt(session) * a.sigma *
                     (a.reg == 4 ? .69 : 1);
        double impulse = engine() % 730 == 0 ? z() * 5 : 0;
        double ret =
            vol * (shock + a.flow + impulse) + .0035 * (a.target - a.p) / a.b.r;
        I next = llround(a.p + a.b.r * ret);
        if (next < a.b.l || next > a.b.u) {
          a.flow *= -.55;
          next = next < a.b.l ? 2 * a.b.l - next : 2 * a.b.u - next;
        }
        a.p = clamp(next, a.b.l, a.b.u);
      }
      constrain();
      for (auto &a : m) {
        a.l = min(a.l, a.p);
        a.h = max(a.h, a.p);
      }
    }
    auto start = iso(t), end = iso(t + 300);
    for (int i = 0; i < M; i++) {
      auto &a = m[i];
      assert(a.l >= a.b.l && a.h <= a.b.u);
      double weight = i >= N ? .55 : 1.45 - .028 * i;
      I cents =
          max(1LL,
              llround(10000 * weight * session * pow(a.activity, .8) *
                      (1 + 350. * (a.h - a.l) / a.b.r) * exp(.65 * z() - .21)));
      a.file << start << ',' << end << ',' << a.o << ',' << a.h << ',' << a.l
             << ',' << a.p << ',' << a.b.r << ',' << a.b.l << ',' << a.b.u
             << ',' << a.upcoming << ',' << names[a.reg] << ',' << cents / 100
             << '.' << cents / 10 % 10 << cents % 10 << '\n';
    }
  }
  for (auto &a : m) {
    assert(a.idx == int(a.games.size()));
    a.file.close();
  }
}
