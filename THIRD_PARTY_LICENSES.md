# Third-party dependencies

No dependency binaries or customer assets are included. The following package versions were exercised with CPython 3.12. SHA-256 values identify the installed dist-info/RECORD files, not the original wheel archives. The permitted ranges in requirements.txt allow platform-specific binary builds. For a frozen deployment use the tested versions for your platform and retain the full installed licenses, including licenses for bundled native libraries.

| Package | Main license or notice | Linux | Windows |
|---|---|---|---|
| numpy | BSD-3-Clause with bundled component notices | 2.5.3 | 2.6.0 |
| scipy | BSD-3-Clause with bundled component notices | 1.18.1 | 1.18.1 |
| trimesh | MIT | 5.1.0 | 5.2.6 |
| manifold3d | Apache-2.0 | 3.5.3 | 3.5.5 |
| rtree | MIT, separate libspatialindex notices | 1.4.1 | 1.4.1 |

## Linux RECORD hashes

```
c3c82508c11c24e7f78acc89fbc49b4d642447631405029fb0525b01d9d8b518  numpy==2.5.3
cda958e21648ffe0b8528473532ef59f89db82bf1fa7d4a9a47161785046e979  scipy==1.18.1
341edb97c0ceb5ac56b313a413b34a548aa44ba5b8ebb8798bfffb8448fcc3b4  trimesh==5.1.0
7b00e88b495f6503e183215378d29880f8763dd4d1a4c8e8709a431109f73b8a  manifold3d==3.5.3
4f403d1bc1ece611674a80978e1df3e4e7763f8b8e0e4d129f71b7d31df9e8f9  rtree==1.4.1
```

## Windows RECORD hashes

```
62b39d372e466a611ec69bb310258f7817887e54287fa696f947d272607fff74  numpy==2.6.0
f8a2c9fa6b3a4e3244840ee41d6878c309e718903cb7bdc743bf96e8dd52b347  scipy==1.18.1
230cb79575bdcfd98798e537717b8aca0eb37b990a76828dae54ccf71aff2fce  trimesh==5.2.6
bc8e872753d440fb64755cea4378d6b0a57b23875e9fe1658bd36b2e3524836a  manifold3d==3.5.5
c54a3e59802e9fd873c4c6c1e09dfee83ce22ee3a1e59d6932042e57194d25e5  rtree==1.4.1
```

The frontend uses the browser's built-in WebGL implementation. Blender, Maya, and ZBrush are separately supplied host applications. Atlas-authored code and documentation in this repository are covered by [LICENSE](LICENSE) (`LicenseRef-Apache-2.0-WITH-MITNC-1.0`); third-party dependencies retain their own upstream licenses without additional restriction.
