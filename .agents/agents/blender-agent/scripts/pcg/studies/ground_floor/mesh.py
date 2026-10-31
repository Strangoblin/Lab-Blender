"""Small closed construction primitives for semantic reference studies.

Coordinates are metres, front is -Y, ground datum is Z=0. No scene writes or
operators occur here; mesh creation belongs to the study writer.
"""
import math


class Mesh:
    def __init__(self):
        self.vertices, self.faces, self.materials = [], [], []

    def add(self, vertices, faces, mat):
        offset = len(self.vertices)
        self.vertices.extend(tuple(float(c) for c in v) for v in vertices)
        self.faces.extend(tuple(offset + i for i in face) for face in faces)
        self.materials.extend([mat] * len(faces))
        return self

    def box(self, center, size, mat):
        if len(size) != 3 or any(not math.isfinite(v) or v <= 0 for v in size):
            raise ValueError('Box size must be positive and finite: ' + repr(size))
        x, y, z = center; a, b, c = (v / 2 for v in size)
        vertices = [(x-a,y-b,z-c),(x+a,y-b,z-c),(x+a,y+b,z-c),(x-a,y+b,z-c),
                    (x-a,y-b,z+c),(x+a,y-b,z+c),(x+a,y+b,z+c),(x-a,y+b,z+c)]
        return self.add(vertices, [(3,2,1,0),(4,5,6,7),(0,1,5,4),
                                   (1,2,6,5),(2,3,7,6),(3,0,4,7)], mat)

    def _prism(self, profile, low, high, axis, mat):
        if high <= low or len(profile) < 3:
            raise ValueError('Invalid closed prism')
        area = sum(a[0]*b[1] - b[0]*a[1] for a,b in zip(profile, profile[1:]+profile[:1]))
        profile = list(profile if area > 0 else reversed(profile))
        if abs(area) < 1e-10:
            raise ValueError('Degenerate prism profile')
        n = len(profile)
        make = (lambda p, h: (h, p[0], p[1])) if axis == 0 else (lambda p, h: (p[0], p[1], h))
        vertices = [make(p,h) for h in (low,high) for p in profile]
        faces = [tuple(reversed(range(n))), tuple(range(n,n*2))]
        faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
        return self.add(vertices, faces, mat)

    def prism_x(self, profile_yz, x0, x1, mat):
        return self._prism(list(profile_yz), x0, x1, 0, mat)

    def prism_z(self, profile_xy, z0, z1, mat):
        return self._prism(list(profile_xy), z0, z1, 2, mat)

    def cylinder(self, center, radius, height, mat, segments=12):
        if radius <= 0 or height <= 0 or segments < 3:
            raise ValueError('Invalid cylinder')
        x,y,z = center
        return self.prism_z([(x+radius*math.cos(i*math.tau/segments),
                              y+radius*math.sin(i*math.tau/segments)) for i in range(segments)],
                            z-height/2, z+height/2, mat)

    def beam(self, a, b, width, depth, mat):
        from mathutils import Vector
        a,b = Vector(a),Vector(b); axis = b-a
        if axis.length < 1e-7 or min(width,depth) <= 0:
            raise ValueError('Degenerate beam')
        rotation = axis.to_track_quat('Z','Y')
        local = Mesh().box((0,0,0),(width,depth,axis.length),mat)
        center = (a+b)/2
        return self.add([rotation @ Vector(p) + center for p in local.vertices], local.faces, mat)


class Study:
    def __init__(self, identity, title, category, style):
        self.identity, self.title = identity,title
        self.category,self.style = category,style
        self.parts,self.meta,self.probes = {},{},[]

    def part(self, role):
        return self.parts.setdefault(role, Mesh())

    def solid_grid(self, xs, ys, zs, occupied, role='body', mat='brick'):
        """Boundary of a finite occupied cell complex; no hidden common walls."""
        axes = [list(a) for a in (xs,ys,zs)]
        if any(len(a)<2 or any(y<=x for x,y in zip(a,a[1:])) for a in axes):
            raise ValueError('Strictly increasing grid coordinates required')
        nx,ny,nz = (len(a)-1 for a in axes)
        cells = {(i,j,k) for i in range(nx) for j in range(ny) for k in range(nz)
                 if occupied(i,j,k)} if callable(occupied) else set(occupied)
        if any(not(0<=i<nx and 0<=j<ny and 0<=k<nz) for i,j,k in cells):
            raise ValueError('Occupied cell outside grid')
        vertices,faces,lookup = [],[],{}
        def vertex(key):
            if key not in lookup:
                lookup[key] = len(vertices)
                vertices.append(tuple(axes[d][key[d]] for d in range(3)))
            return lookup[key]
        planes = [((-1,0,0),((0,0,0),(0,0,1),(0,1,1),(0,1,0))),
                  ((1,0,0),((1,0,0),(1,1,0),(1,1,1),(1,0,1))),
                  ((0,-1,0),((0,0,0),(1,0,0),(1,0,1),(0,0,1))),
                  ((0,1,0),((0,1,0),(0,1,1),(1,1,1),(1,1,0))),
                  ((0,0,-1),((0,0,0),(0,1,0),(1,1,0),(1,0,0))),
                  ((0,0,1),((0,0,1),(1,0,1),(1,1,1),(0,1,1)))]
        for i,j,k in sorted(cells):
            for delta, corners in planes:
                if (i+delta[0],j+delta[1],k+delta[2]) not in cells:
                    faces.append(tuple(vertex((i+v[0],j+v[1],k+v[2])) for v in corners))
        self.part(role).add(vertices,faces,mat)

    def window(self, x, y, sill, width, height, facade='front', frame='ivory', glazing='glass', sash=True):
        sign = -1 if facade == 'front' else 1
        if facade not in ('front','back') or min(width,height)<=0.12:
            raise ValueError('Unsupported window')
        border = min(0.075,width/12,height/14)
        mesh = self.part('windows')
        mesh.box((x,y+sign*0.037,sill+height/2),(width,0.065,height),glazing)
        for xx in (x-width/2+border/2,x+width/2-border/2):
            mesh.box((xx,y+sign*0.087,sill+height/2),(border,0.09,height),frame)
        for zz in (sill+border/2,sill+height-border/2):
            mesh.box((x,y+sign*0.087,zz),(width-2*border,0.09,border),frame)
        if sash:
            mesh.box((x,y+sign*0.104,sill+height*0.5),(width-2*border,0.06,border),frame)
            mesh.box((x,y+sign*0.104,sill+height*0.5),(border*0.65,0.055,height-2*border),frame)
        mesh.box((x,y+sign*0.12,sill-0.045),(width+0.18,0.28,0.09),frame)

    def door(self, x, y, z, width, height, mat='wood', facade='front'):
        sign = -1 if facade == 'front' else 1
        mesh = self.part('doors')
        mesh.box((x,y+sign*0.045,z+height/2),(width,0.08,height),mat)
        for xx in (x-width/2-0.055,x+width/2+0.055):
            mesh.box((xx,y+sign*0.09,z+height/2),(0.11,0.18,height+0.11),'ivory' if mat=='wood' else 'metal')
        mesh.box((x,y+sign*0.09,z+height+0.055),(width,0.18,0.11),'ivory' if mat=='wood' else 'metal')
        for zz in (z+height*0.25,z+height*0.67):
            mesh.box((x,y+sign*0.095,zz),(width*0.72,0.035,height*0.24),mat)
        mesh.box((x+width*0.32,y+sign*0.14,z+height*0.48),(0.035,0.055,0.15),'metal_light')
