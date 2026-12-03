// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @notice Hash commitments only. The writer attests to recording data, not its real-world truth.
contract FarmChainEvidence {
    address public immutable owner;
    struct Evidence { bytes32 entityId; bytes32 dataHash; bytes32 eventType; uint256 timestamp; }
    mapping(bytes32 => Evidence) private evidence;
    event Anchored(bytes32 indexed eventId, bytes32 indexed entityId, bytes32 dataHash, bytes32 eventType);
    constructor() { owner = msg.sender; }
    function anchor(bytes32 eventId, bytes32 entityId, bytes32 dataHash, bytes32 eventType) external {
        require(msg.sender == owner, "Unauthorized writer");
        require(eventId != bytes32(0) && dataHash != bytes32(0), "Empty commitment");
        if (evidence[eventId].timestamp != 0) {
            require(evidence[eventId].dataHash == dataHash && evidence[eventId].entityId == entityId && evidence[eventId].eventType == eventType, "Immutable evidence");
            return;
        }
        evidence[eventId] = Evidence(entityId, dataHash, eventType, block.timestamp);
        emit Anchored(eventId, entityId, dataHash, eventType);
    }
    function getEvidence(bytes32 eventId) external view returns (bytes32, bytes32, bytes32, uint256) {
        Evidence memory item = evidence[eventId];
        return (item.entityId, item.dataHash, item.eventType, item.timestamp);
    }
}
