"""OBJ + rhino3dm .3dm export for the surrogate meshes."""


def write_obj(named_meshes, path):
    """named_meshes: dict[str, Mesh]. Single combined OBJ with one
    `o <name>` group per entry."""
    with open(path, "w") as f:
        f.write("# Old Man River City -- Linux surrogate export\n")
        offset = 0
        for name, mesh in named_meshes.items():
            f.write("o %s\n" % name)
            for x, y, z in mesh.vertices:
                f.write("v %.6f %.6f %.6f\n" % (x, y, z))
            for face in mesh.faces:
                idx = " ".join(str(i + offset + 1) for i in face)
                f.write("f %s\n" % idx)
            offset += len(mesh.vertices)


def write_3dm(named_meshes, path):
    import rhino3dm as r3d

    model = r3d.File3dm()
    for name, mesh in named_meshes.items():
        if len(mesh.vertices) == 0:
            continue
        m = r3d.Mesh()
        for x, y, z in mesh.vertices:
            m.Vertices.Add(x, y, z)
        for face in mesh.faces:
            if len(face) == 3:
                m.Faces.AddFace(face[0], face[1], face[2])
            else:
                m.Faces.AddFace(face[0], face[1], face[2], face[3])
        m.Normals.ComputeNormals()
        m.Compact()

        attrs = r3d.ObjectAttributes()
        attrs.Name = name
        model.Objects.AddMesh(m, attrs)

    model.Write(path, 0)
