"""Solve the real vibration modes of a free-edge Kirchhoff plate (square + circular)
by the Rayleigh-Ritz method. No pattern formulas: the shapes come out of the plate
energy equations. Outputs nondimensional eigenvalues + mode shapes for the web app.

lambda = omega * L^2 * sqrt(rho*h/D), L = side (square) or radius (disk).
"""
import numpy as np, json, scipy.linalg as sl
from numpy.polynomial import legendre as Lg

NU = 0.3
DEG = 30          # Legendre degree per axis
GRID = 128
NMODES = 160

def basis_1d(x, deg):
    V = np.zeros((deg, 3, len(x)))
    for i in range(deg):
        c = np.zeros(i + 1); c[i] = 1
        V[i, 0] = Lg.legval(x, c)
        V[i, 1] = Lg.legval(x, Lg.legder(c, 1))
        V[i, 2] = Lg.legval(x, Lg.legder(c, 2))
    return V

def assemble(X, Y, Wq, deg):
    """K (strain energy) and M (kinetic) at quadrature points X,Y with weights Wq."""
    bx, by = basis_1d(X, deg), basis_1d(Y, deg)
    idx = [(i, j) for i in range(deg) for j in range(deg) if i + j < deg + 4]
    w   = np.array([bx[i,0]*by[j,0] for i,j in idx])
    wxx = np.array([bx[i,2]*by[j,0] for i,j in idx])
    wyy = np.array([bx[i,0]*by[j,2] for i,j in idx])
    wxy = np.array([bx[i,1]*by[j,1] for i,j in idx])
    Q = lambda A, B: (A * Wq) @ B.T
    K = Q(wxx,wxx) + Q(wyy,wyy) + NU*(Q(wxx,wyy) + Q(wyy,wxx)) + 2*(1-NU)*Q(wxy,wxy)
    M = Q(w, w)
    return K, M, idx

def solve(K, M):
    # orthonormalise M (drop ill-conditioned directions), then standard eigenproblem
    s, U = np.linalg.eigh(M)
    keep = s > s.max() * 1e-12
    T = U[:, keep] / np.sqrt(s[keep])
    ev, V = np.linalg.eigh(T.T @ K @ T)
    return ev, T @ V

def field(coef, idx, X, Y, deg):
    bx, by = basis_1d(X, deg), basis_1d(Y, deg)
    B = np.array([bx[i,0]*by[j,0] for i,j in idx])
    return coef.T @ B

def run(shape):
    if shape == 'square':
        g, gw = Lg.leggauss(64)
        X, Y = np.meshgrid(g, g); W = np.outer(gw, gw)
        X, Y, W = X.ravel(), Y.ravel(), W.ravel()
        scale = 2.0 ** 2          # coords side=2 -> lambda for side L
    else:
        rg, rw = Lg.leggauss(60); r = (rg + 1) / 2; rw = rw / 2
        nt = 160; th = np.arange(nt) * 2*np.pi/nt
        R, TH = np.meshgrid(r, th)
        X, Y = (R*np.cos(TH)).ravel(), (R*np.sin(TH)).ravel()
        W = (np.outer(np.ones(nt), rw * r) * 2*np.pi/nt).ravel()
        scale = 1.0               # radius = 1 already
    deg = DEG if shape == 'square' else 26
    K, M, idx = assemble(X, Y, W, deg)
    ev, C = solve(K, M)
    lam = np.sqrt(np.clip(ev, 0, None)) * scale
    good = lam > 1.0               # drop 3 rigid-body modes
    lam, C = lam[good][:NMODES], C[:, good][:, :NMODES]
    gx = np.linspace(-1, 1, GRID); GX, GY = np.meshgrid(gx, gx)
    F = field(C, idx, GX.ravel(), GY.ravel(), deg).reshape(len(lam), GRID, GRID)
    if shape == 'disk':
        F[:, (GX**2 + GY**2) > 1] = 0
    F /= np.abs(F).reshape(len(lam), -1).max(1)[:, None, None]
    # drive point = centre: modal participation phi_k(centre)
    return lam, F

out = {'nu': NU, 'grid': GRID}
for shape in ['square', 'disk']:
    lam, F = run(shape)
    print(shape, 'first lambdas:', np.round(lam[:8], 3))
    q = np.clip(np.round(F * 127), -127, 127).astype(np.int8)
    q.tofile(f'/Users/dylancrowe/dylan-crowe-music/cymatics/modes_{shape}.bin')
    out[shape] = {'lambda': [round(float(v), 5) for v in lam], 'n': len(lam)}
json.dump(out, open('/Users/dylancrowe/dylan-crowe-music/cymatics/modes.json', 'w'))
