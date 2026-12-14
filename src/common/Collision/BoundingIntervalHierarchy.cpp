/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "BoundingIntervalHierarchy.h"

#include <climits>
#include <new>
#include <utility>

#ifdef _MSC_VER
#define isnan _isnan
#else
#define isnan std::isnan
#endif

namespace
{
    bool GetRemainingBytes(FILE* file, uint64& remaining)
    {
        long const position = ftell(file);
        if (position < 0 || fseek(file, 0, SEEK_END) != 0)
            return false;

        long const end = ftell(file);
        if (end < position || fseek(file, position, SEEK_SET) != 0)
            return false;

        remaining = uint64(end - position);
        return true;
    }

    bool ValidateTree(std::vector<uint32> const& tree, std::vector<uint32> const& objects,
        G3D::Vector3 const& lo, G3D::Vector3 const& hi)
    {
        uint32 const objectCount = uint32(objects.size());
        if (!objectCount)
            return tree.size() == 3 && tree[0] == (3u << 30u) && tree[1] == 0 && tree[2] == 0;

        for (uint32 axis = 0; axis < 3; ++axis)
            if (!std::isfinite(lo[axis]) || !std::isfinite(hi[axis]) || lo[axis] > hi[axis])
                return false;

        std::vector<uint8> objectSeen(objectCount, 0);
        for (uint32 object : objects)
        {
            if (object >= objectCount || objectSeen[object])
                return false;
            objectSeen[object] = 1;
        }

        uint32 const nodeCount = uint32(tree.size() / 3);
        std::vector<uint8> nodeSeen(nodeCount, 0);
        std::vector<uint8> objectCovered(objectCount, 0);
        std::vector<std::pair<uint32, uint32>> pendingNodes;
        pendingNodes.emplace_back(0, 1);

        auto queueChild = [&](uint32 child, uint32 parent, uint32 depth)
        {
            if (child % 3 || child <= parent || child > tree.size() - 3 || depth >= MAX_STACK_SIZE)
                return false;
            pendingNodes.emplace_back(child, depth + 1);
            return true;
        };

        while (!pendingNodes.empty())
        {
            auto const [node, depth] = pendingNodes.back();
            pendingNodes.pop_back();
            uint32 const nodeNumber = node / 3;
            if (nodeNumber >= nodeCount || nodeSeen[nodeNumber])
                return false;
            nodeSeen[nodeNumber] = 1;

            uint32 const descriptor = tree[node];
            uint32 const axis = descriptor >> 30;
            bool const bvh2 = (descriptor & 0x20000000u) != 0;
            uint32 const payload = descriptor & 0x1FFFFFFFu;

            if (axis == 3)
            {
                uint32 const leafCount = tree[node + 1];
                if (bvh2 || !leafCount || tree[node + 2] != 0 || payload > objectCount || leafCount > objectCount - payload)
                    return false;
                for (uint32 i = payload; i < payload + leafCount; ++i)
                {
                    if (objectCovered[i])
                        return false;
                    objectCovered[i] = 1;
                }
                continue;
            }

            float const leftClip = intBitsToFloat(tree[node + 1]);
            float const rightClip = intBitsToFloat(tree[node + 2]);
            if (isnan(leftClip) || isnan(rightClip))
                return false;

            if (bvh2)
            {
                if (!std::isfinite(leftClip) || !std::isfinite(rightClip) || leftClip > rightClip ||
                    !queueChild(payload, node, depth))
                    return false;
                continue;
            }

            bool const hasLeft = std::isfinite(leftClip);
            bool const hasRight = std::isfinite(rightClip);
            if ((!hasLeft && leftClip != -G3D::inf()) || (!hasRight && rightClip != G3D::inf()) ||
                (!hasLeft && !hasRight))
                return false;
            if (hasLeft && !queueChild(payload, node, depth))
                return false;
            if (hasRight && (payload > std::numeric_limits<uint32>::max() - 3 ||
                !queueChild(payload + 3, node, depth)))
                return false;
        }

        return std::all_of(nodeSeen.begin(), nodeSeen.end(), [](uint8 seen) { return seen != 0; }) &&
            std::all_of(objectCovered.begin(), objectCovered.end(), [](uint8 covered) { return covered != 0; });
    }
}

void BIH::buildHierarchy(std::vector<uint32>& tempTree, buildData& dat, BuildStats& stats)
{
    // create space for the first node
    // cppcheck-suppress integerOverflow
    tempTree.push_back(uint32(3 << 30)); // dummy leaf
    tempTree.insert(tempTree.end(), 2, 0);
    //tempTree.add(0);

    // seed bbox
    AABound gridBox = { bounds.low(), bounds.high() };
    AABound nodeBox = gridBox;
    // seed subdivide function
    subdivide(0, dat.numPrims - 1, tempTree, dat, gridBox, nodeBox, 0, 1, stats);
}

void BIH::subdivide(int left, int right, std::vector<uint32>& tempTree, buildData& dat, AABound& gridBox, AABound& nodeBox, int nodeIndex, int depth, BuildStats& stats)
{
    if ((right - left + 1) <= dat.maxPrims || depth >= MAX_STACK_SIZE)
    {
        // write leaf node
        stats.updateLeaf(depth, right - left + 1);
        createNode(tempTree, nodeIndex, left, right);
        return;
    }
    // calculate extents
    int axis = -1, prevAxis, rightOrig;
    float clipL = G3D::fnan(), clipR = G3D::fnan(), prevClip = G3D::fnan();
    float split = G3D::fnan(), prevSplit;
    bool wasLeft = true;
    while (true)
    {
        prevAxis = axis;
        prevSplit = split;
        // perform quick consistency checks
        G3D::Vector3 d( gridBox.hi - gridBox.lo );
        if (d.x < 0 || d.y < 0 || d.z < 0)
        {
            throw std::logic_error("negative node extents");
        }
        for (int i = 0; i < 3; i++)
        {
            if (nodeBox.hi[i] < gridBox.lo[i] || nodeBox.lo[i] > gridBox.hi[i])
            {
                //UI.printError(Module.ACCEL, "Reached tree area in error - discarding node with: %d objects", right - left + 1);
                throw std::logic_error("invalid node overlap");
            }
        }
        // find longest axis
        axis = d.primaryAxis();
        split = 0.5f * (gridBox.lo[axis] + gridBox.hi[axis]);
        // partition L/R subsets
        clipL = -G3D::inf();
        clipR = G3D::inf();
        rightOrig = right; // save this for later
        float nodeL = G3D::inf();
        float nodeR = -G3D::inf();
        for (int i = left; i <= right;)
        {
            int obj = dat.indices[i];
            float minb = dat.primBound[obj].low()[axis];
            float maxb = dat.primBound[obj].high()[axis];
            float center = (minb + maxb) * 0.5f;
            if (center <= split)
            {
                // stay left
                i++;
                if (clipL < maxb)
                {
                    clipL = maxb;
                }
            }
            else
            {
                // move to the right most
                int t = dat.indices[i];
                dat.indices[i] = dat.indices[right];
                dat.indices[right] = t;
                right--;
                if (clipR > minb)
                {
                    clipR = minb;
                }
            }
            nodeL = std::min(nodeL, minb);
            nodeR = std::max(nodeR, maxb);
        }
        // check for empty space
        if (nodeL > nodeBox.lo[axis] && nodeR < nodeBox.hi[axis])
        {
            float nodeBoxW = nodeBox.hi[axis] - nodeBox.lo[axis];
            float nodeNewW = nodeR - nodeL;
            // node box is too big compare to space occupied by primitives?
            if (1.3f * nodeNewW < nodeBoxW)
            {
                stats.updateBVH2();
                int nextIndex = tempTree.size();
                // allocate child
                tempTree.push_back(0);
                tempTree.push_back(0);
                tempTree.push_back(0);
                // write bvh2 clip node
                stats.updateInner();
                tempTree[nodeIndex + 0] = (axis << 30) | (1 << 29) | nextIndex;
                tempTree[nodeIndex + 1] = floatToRawIntBits(nodeL);
                tempTree[nodeIndex + 2] = floatToRawIntBits(nodeR);
                // update nodebox and recurse
                nodeBox.lo[axis] = nodeL;
                nodeBox.hi[axis] = nodeR;
                subdivide(left, rightOrig, tempTree, dat, gridBox, nodeBox, nextIndex, depth + 1, stats);
                return;
            }
        }
        // ensure we are making progress in the subdivision
        if (right == rightOrig)
        {
            // all left
            if (prevAxis == axis && G3D::fuzzyEq(prevSplit, split))
            {
                // we are stuck here - create a leaf
                stats.updateLeaf(depth, right - left + 1);
                createNode(tempTree, nodeIndex, left, right);
                return;
            }
            if (clipL <= split)
            {
                // keep looping on left half
                gridBox.hi[axis] = split;
                prevClip = clipL;
                wasLeft = true;
                continue;
            }
            gridBox.hi[axis] = split;
            prevClip = G3D::fnan();
        }
        else if (left > right)
        {
            // all right
            right = rightOrig;
            if (prevAxis == axis && G3D::fuzzyEq(prevSplit, split))
            {
                // we are stuck here - create a leaf
                stats.updateLeaf(depth, right - left + 1);
                createNode(tempTree, nodeIndex, left, right);
                return;
            }
            if (clipR >= split)
            {
                // keep looping on right half
                gridBox.lo[axis] = split;
                prevClip = clipR;
                wasLeft = false;
                continue;
            }
            gridBox.lo[axis] = split;
            prevClip = G3D::fnan();
        }
        else
        {
            // we are actually splitting stuff
            if (prevAxis != -1 && !isnan(prevClip))
            {
                // second time through - lets create the previous split
                // since it produced empty space
                int nextIndex = tempTree.size();
                // allocate child node
                tempTree.push_back(0);
                tempTree.push_back(0);
                tempTree.push_back(0);
                if (wasLeft)
                {
                    // create a node with a left child
                    // write leaf node
                    stats.updateInner();
                    tempTree[nodeIndex + 0] = (prevAxis << 30) | nextIndex;
                    tempTree[nodeIndex + 1] = floatToRawIntBits(prevClip);
                    tempTree[nodeIndex + 2] = floatToRawIntBits(G3D::inf());
                }
                else
                {
                    // create a node with a right child
                    // write leaf node
                    stats.updateInner();
                    tempTree[nodeIndex + 0] = (prevAxis << 30) | (nextIndex - 3);
                    tempTree[nodeIndex + 1] = floatToRawIntBits(-G3D::inf());
                    tempTree[nodeIndex + 2] = floatToRawIntBits(prevClip);
                }
                // count stats for the unused leaf
                depth++;
                stats.updateLeaf(depth, 0);
                // now we keep going as we are, with a new nodeIndex:
                nodeIndex = nextIndex;
            }
            break;
        }
    }
    // compute index of child nodes
    int nextIndex = tempTree.size();
    // allocate left node
    int nl = right - left + 1;
    int nr = rightOrig - (right + 1) + 1;
    if (nl > 0)
    {
        tempTree.push_back(0);
        tempTree.push_back(0);
        tempTree.push_back(0);
    }
    else
    {
        nextIndex -= 3;
    }
    // allocate right node
    if (nr > 0)
    {
        tempTree.push_back(0);
        tempTree.push_back(0);
        tempTree.push_back(0);
    }
    // write leaf node
    stats.updateInner();
    tempTree[nodeIndex + 0] = (axis << 30) | nextIndex;
    tempTree[nodeIndex + 1] = floatToRawIntBits(clipL);
    tempTree[nodeIndex + 2] = floatToRawIntBits(clipR);
    // prepare L/R child boxes
    AABound gridBoxL(gridBox), gridBoxR(gridBox);
    AABound nodeBoxL(nodeBox), nodeBoxR(nodeBox);
    gridBoxL.hi[axis] = gridBoxR.lo[axis] = split;
    nodeBoxL.hi[axis] = clipL;
    nodeBoxR.lo[axis] = clipR;
    // recurse
    if (nl > 0)
    {
        subdivide(left, right, tempTree, dat, gridBoxL, nodeBoxL, nextIndex, depth + 1, stats);
    }
    else
    {
        stats.updateLeaf(depth + 1, 0);
    }
    if (nr > 0)
    {
        subdivide(right + 1, rightOrig, tempTree, dat, gridBoxR, nodeBoxR, nextIndex + 3, depth + 1, stats);
    }
    else
    {
        stats.updateLeaf(depth + 1, 0);
    }
}

bool BIH::writeToFile(FILE* wf) const
{
    if (tree.size() > std::numeric_limits<uint32>::max() || objects.size() > std::numeric_limits<uint32>::max())
        return false;

    uint32 treeSize = uint32(tree.size());
    uint32 check = 0, count;
    check += fwrite(&bounds.low(), sizeof(float), 3, wf);
    check += fwrite(&bounds.high(), sizeof(float), 3, wf);
    check += fwrite(&treeSize, sizeof(uint32), 1, wf);
    if (treeSize)
        check += fwrite(tree.data(), sizeof(uint32), treeSize, wf);
    count = uint32(objects.size());
    check += fwrite(&count, sizeof(uint32), 1, wf);
    if (count)
        check += fwrite(objects.data(), sizeof(uint32), count, wf);
    return check == (3 + 3 + 2 + treeSize + count);
}

bool BIH::readFromFile(FILE* rf)
{
    uint32 treeSize = 0;
    G3D::Vector3 lo, hi;
    if (fread(&lo, sizeof(float), 3, rf) != 3 || fread(&hi, sizeof(float), 3, rf) != 3 ||
        fread(&treeSize, sizeof(uint32), 1, rf) != 1 || treeSize < 3 || treeSize % 3 ||
        treeSize > 0x1FFFFFFFu || treeSize > std::vector<uint32>().max_size())
        return false;

    uint64 const treeBytes = uint64(treeSize) * sizeof(uint32);
    uint64 remaining = 0;
    long const treeOffset = ftell(rf);
    if (treeOffset < 0 || treeBytes > LONG_MAX || !GetRemainingBytes(rf, remaining) ||
        treeBytes + sizeof(uint32) > remaining || fseek(rf, long(treeBytes), SEEK_CUR) != 0)
        return false;

    uint32 count = 0;
    if (fread(&count, sizeof(uint32), 1, rf) != 1 || count > 0x1FFFFFFFu || count > std::vector<uint32>().max_size() ||
        uint64(treeSize / 3) > uint64(MAX_STACK_SIZE) * std::max<uint64>(1, count) ||
        !GetRemainingBytes(rf, remaining) || uint64(count) * sizeof(uint32) > remaining ||
        fseek(rf, treeOffset, SEEK_SET) != 0)
        return false;

    std::vector<uint32> newTree;
    std::vector<uint32> newObjects;
    try
    {
        newTree.resize(treeSize);
        newObjects.resize(count);
        uint32 serializedCount = 0;
        if (fread(newTree.data(), sizeof(uint32), treeSize, rf) != treeSize ||
            fread(&serializedCount, sizeof(uint32), 1, rf) != 1 || serializedCount != count ||
            (count && fread(newObjects.data(), sizeof(uint32), count, rf) != count) ||
            !ValidateTree(newTree, newObjects, lo, hi))
            return false;
    }
    catch (std::bad_alloc const&)
    {
        return false;
    }

    tree.swap(newTree);
    objects.swap(newObjects);
    bounds = G3D::AABox(lo, hi);
    return true;
}

void BIH::BuildStats::updateLeaf(int depth, int n)
{
    numLeaves++;
    minDepth = std::min(depth, minDepth);
    maxDepth = std::max(depth, maxDepth);
    sumDepth += depth;
    minObjects = std::min(n, minObjects);
    maxObjects = std::max(n, maxObjects);
    sumObjects += n;
    int nl = std::min(n, 5);
    ++numLeavesN[nl];
}

void BIH::BuildStats::printStats()
{
    printf("Tree stats:\n");
    printf("  * Nodes:          %d\n", numNodes);
    printf("  * Leaves:         %d\n", numLeaves);
    printf("  * Objects: min    %d\n", minObjects);
    printf("             avg    %.2f\n", (float) sumObjects / numLeaves);
    printf("           avg(n>0) %.2f\n", (float) sumObjects / (numLeaves - numLeavesN[0]));
    printf("             max    %d\n", maxObjects);
    printf("  * Depth:   min    %d\n", minDepth);
    printf("             avg    %.2f\n", (float) sumDepth / numLeaves);
    printf("             max    %d\n", maxDepth);
    printf("  * Leaves w/: N=0  %3d%%\n", 100 * numLeavesN[0] / numLeaves);
    printf("               N=1  %3d%%\n", 100 * numLeavesN[1] / numLeaves);
    printf("               N=2  %3d%%\n", 100 * numLeavesN[2] / numLeaves);
    printf("               N=3  %3d%%\n", 100 * numLeavesN[3] / numLeaves);
    printf("               N=4  %3d%%\n", 100 * numLeavesN[4] / numLeaves);
    printf("               N>4  %3d%%\n", 100 * numLeavesN[5] / numLeaves);
    printf("  * BVH2 nodes:     %d (%3d%%)\n", numBVH2, 100 * numBVH2 / (numNodes + numLeaves - 2 * numBVH2));
}
